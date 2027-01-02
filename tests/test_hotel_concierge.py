from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.services.orchestrator_service as orchestrator_module
from app.db.models import SupportTicket
from app.db.postgres import Base
from app.schemas.hotel import BookingCreate
from app.services.orchestrator_service import orchestrator
from app.core.text_format import plain_text_for_speech_and_ui


def test_markdown_is_removed_from_guest_and_tts_text():
    formatted = """# Hotel Raag

**Room types**
- Standard Room
- Deluxe Room
1. Spa

Visit **Hotel Raag** at [our desk](https://example.com)."""

    plain = plain_text_for_speech_and_ui(formatted)

    assert "*" not in plain
    assert "#" not in plain
    assert "[our desk]" not in plain
    assert "https://" not in plain


def test_greeting_does_not_require_rag(monkeypatch):
    monkeypatch.setattr(
        orchestrator_module.conversation_log,
        "get_thread_messages",
        lambda thread_id: [],
    )
    monkeypatch.setattr(
        orchestrator_module.conversation_log,
        "get_booking_draft",
        lambda thread_id: None,
    )
    monkeypatch.setattr(
        orchestrator_module.rag_service,
        "retrieve_all",
        lambda query, k=5: (_ for _ in ()).throw(
            AssertionError("RAG should not run for a greeting")
        ),
    )

    result = orchestrator.respond("Hello", "greeting-thread")

    assert result["route"] == "greeting"
    assert "Hotel Raag" in result["answer"]
    assert result["citations"] == []


def test_general_knowledge_question_is_out_of_scope(monkeypatch):
    monkeypatch.setattr(
        orchestrator_module.conversation_log,
        "get_thread_messages",
        lambda thread_id: [],
    )
    monkeypatch.setattr(
        orchestrator_module.conversation_log,
        "get_booking_draft",
        lambda thread_id: None,
    )
    monkeypatch.setattr(
        orchestrator_module.rag_service,
        "retrieve_all",
        lambda query, k=5: [],
    )

    class LLMThatMustNotRun:
        def invoke(self, prompt):
            raise AssertionError("LLM should not run without hotel RAG context")

    monkeypatch.setattr(orchestrator_module, "llm", LLMThatMustNotRun())

    result = orchestrator.respond("What is the moon of Earth called?", "test-thread")

    assert result["route"] == "out_of_scope"
    assert "Hotel Raag" in result["answer"]
    assert result["citations"] == []


def test_manager_request_creates_support_ticket(monkeypatch):
    monkeypatch.setattr(
        orchestrator_module.conversation_log,
        "get_thread_messages",
        lambda thread_id: [],
    )
    monkeypatch.setattr(
        orchestrator_module.conversation_log,
        "get_booking_draft",
        lambda thread_id: None,
    )
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)

    with session_factory() as db:
        result = orchestrator.respond(
            "I need to speak to the hotel manager",
            "manager-thread",
            db=db,
        )
        ticket = db.query(SupportTicket).one()

    assert result["route"] == "manager_ticket"
    assert ticket.priority == "high"
    assert ticket.thread_id == "manager-thread"
    assert ticket.status == "open"


def test_booking_requires_check_out_after_check_in():
    with pytest.raises(ValueError):
        BookingCreate(
            guest_name="Aarav",
            email="aarav@example.com",
            room_type="Suite",
            check_in=date(2027, 2, 10),
            check_out=date(2027, 2, 10),
            guest_count=2,
        )


def test_duplicate_booking_is_not_inserted(monkeypatch):
    from app.services.booking_service import save_booking
    from app.schemas.hotel import BookingDetails

    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)

    details = BookingDetails(
        guest_name="Aarav",
        email="aarav@example.com",
        room_type="Deluxe",
        check_in=date(2027, 3, 10),
        check_out=date(2027, 3, 12),
        guest_count=2,
    )

    with session_factory() as db:
        created, first = save_booking(db, details)
        duplicate, second = save_booking(db, details)

    assert created is True
    assert first is not None
    assert duplicate is False
    assert second is not None
