import pytest
from fastapi import HTTPException

from app.services.ingestion_service import extract_text, ingest_document


def test_extract_text_from_utf8_txt():
    assert extract_text("notes.txt", "काठमाडौ".encode("utf-8")) == "काठमाडौ"


def test_rejects_unsupported_document(monkeypatch):
    with pytest.raises(HTTPException) as exc:
        ingest_document(object(), "notes.docx", b"hello")
    assert exc.value.status_code == 400


def test_rejects_files_over_15_mb(monkeypatch):
    content = b"x" * (15 * 1024 * 1024 + 1)
    with pytest.raises(HTTPException) as exc:
        ingest_document(object(), "notes.txt", content)
    assert exc.value.status_code == 413
