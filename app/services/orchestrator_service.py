from app.services.llm_service import llm
from app.core.logging_config import get_logger
from app.services.conversation_log_service import conversation_log
from app.services.rag_service import rag_service
from app.db.models import SupportTicket
from app.services.booking_service import (
    extract_booking_intent,
    save_booking,
    validate_booking,
)
from app.core.text_format import plain_text_for_speech_and_ui
from sqlalchemy.orm import Session

logger = get_logger(__name__)

class OrchestratorService:
    MIN_CITATION_SCORE = 0.45
    OUT_OF_SCOPE_ANSWER = (
        "म Hotel Raag को आधिकारिक कागजातमा उपलब्ध जानकारीबाट मात्र सहयोग गर्न सक्छु। "
        "त्यो विवरण मसँग उपलब्ध छैन।"
    )
    MANAGER_KEYWORDS = (
        "manager", "hotel manager", "talk to staff", "speak to staff",
        "speak to someone", "प्रबन्धक", "व्यवस्थापक", "म्यानेजर", "होटेल कर्मचारी",
    )
    BOOKING_KEYWORDS = (
        "book", "booking", "reservation", "reserve",
        "बुक", "बुकिंग", "आरक्षण", "room", "रूम", "कोठा",
    )
    CONFIRMATION_WORDS = (
        "confirm", "confirmed", "yes", "ok", "done", "पक्का",
        "सक्क", "हो", "ठीक", "कन्फर्म",
    )
    GREETING_WORDS = (
        "hello", "hi", "hey", "good morning", "good evening",
        "good afternoon", "namaste", "नमस्ते", "हेलो", "हाइ",
    )

    def __init__(self):
        logger.info("Orchestrator ready.")

    def _intent(self, transcript: str) -> str:
        text = transcript.lower()
        normalized = " ".join(text.strip(" .,!?").split())
        greeting_only = (
            normalized in self.GREETING_WORDS
            or len(normalized.split()) <= 2
            and any(normalized.startswith(keyword) for keyword in self.GREETING_WORDS)
        )
        if greeting_only:
            return "greeting"
        if any(keyword in text for keyword in self.MANAGER_KEYWORDS):
            return "manager"
        if any(keyword in text for keyword in self.BOOKING_KEYWORDS):
            return "booking"
        return "hotel"

    def _confirmation_requested(self, transcript: str) -> bool:
        text = transcript.lower()
        return any(word in text for word in self.CONFIRMATION_WORDS)

    def respond(
        self,
        transcript: str,
        thread_id: str,
        mode: str = "smart",
        document_id: int | None = None,
        db: Session | None = None,
    ) -> dict:
        history = conversation_log.get_thread_messages(thread_id)
        history_text = "\n".join(
            f"{turn['role']}: {turn['content']}"
            for turn in history[-12:]
        )

        citations = []
        intent = self._intent(transcript)

        draft = conversation_log.get_booking_draft(thread_id)
        if draft and draft.get("awaiting_confirmation"):
            if self._confirmation_requested(transcript):
                booking, invalid = validate_booking(draft)
                if booking is None:
                    answer = (
                        "Booking details जाँच्न सकिएन। कृपया "
                        + ", ".join(str(field) for field in invalid)
                        + " दोहोर्याउनुहोस्।"
                    )
                    return {"answer": answer, "route": "booking", "citations": citations}
                was_created, booking_row = save_booking(db, booking) if db is not None else (False, None)
                if was_created and booking_row is not None:
                    conversation_log.clear_booking_draft(thread_id)
                    answer = (
                        f"Hotel Raag booking #{booking_row.id} confirm भएको छ। "
                        f"{booking.guest_name} को {booking.room_type} room "
                        f"{booking.check_in} देखि {booking.check_out} सम्म reserved छ।"
                    )
                    return {"answer": answer, "route": "booking_confirmed", "citations": citations}
                if booking_row is not None:
                    conversation_log.clear_booking_draft(thread_id)
                    answer = (
                        f"Booking #{booking_row.id} पहिले नै पुष्टि भइसकेको छ। "
                        "यसै booking लागि दोहोर्याइएको छैन।"
                    )
                    return {"answer": answer, "route": "booking_duplicate", "citations": citations}
                answer = "Booking save गर्न database उपलब्ध छैन।"
                return {"answer": answer, "route": "booking_error", "citations": citations}
            if "cancel" in transcript.lower() or "रद्द" in transcript:
                conversation_log.clear_booking_draft(thread_id)
                answer = "Booking रद्द गरिएको छ।"
                return {"answer": answer, "route": "booking_cancelled", "citations": citations}

        if intent == "greeting":
            answer = (
                "नमस्ते! म Hotel Raag को voice concierge हुँ। "
                "म तपाईंलाई Hotel की जानकारी, room booking, वा staff लाई महत्वपूर्ण "
                "सन्देश पठाउन सहयोग गर्न सक्छु।"
            )
            return {"answer": answer, "route": "greeting", "citations": citations}

        if intent == "manager":
            if db is not None:
                ticket = SupportTicket(
                    subject="Guest requested to speak with a manager",
                    message=transcript,
                    priority="high",
                    thread_id=thread_id,
                )
                db.add(ticket)
                db.commit()
                db.refresh(ticket)
                answer = (
                    f"तपाईंको महत्वपूर्ण सन्देशका लागि Manager escalation टिकट #{ticket.id} "
                    "बनाइएको छ। Hotel staff लाई सूचित गरिएको छ।"
                )
            else:
                answer = (
                    "तपाईंका सन्देशलाई Manager को लागि escalation गर्न सकिन्छ। "
                    "कृपया Guest name, room number, र समस्या साझा गर्नुहोस्।"
                )
            return {"answer": answer, "route": "manager_ticket", "citations": citations}

        if intent == "booking":
            conversation_text = history_text
            if conversation_text:
                conversation_text += "\n"
            conversation_text += f"user: {transcript}"

            draft = conversation_log.get_booking_draft(thread_id) or {}
            extracted = extract_booking_intent(conversation_text)

            if extracted.get("wants_booking") or draft:
                for field in (
                    "guest_name",
                    "email",
                    "phone",
                    "room_type",
                    "check_in",
                    "check_out",
                    "guest_count",
                    "special_requests",
                ):
                    value = extracted.get(field)
                    if value not in (None, ""):
                        draft[field] = value
                conversation_log.set_booking_draft(thread_id, draft)
            else:
                intent = "hotel"

            if intent == "booking":
                required_fields = (
                    "guest_name",
                    "email",
                    "room_type",
                    "check_in",
                    "check_out",
                    "guest_count",
                )
                missing = [field for field in required_fields if not draft.get(field)]

                if missing:
                    labels = {
                        "guest_name": "guest name",
                        "email": "email",
                        "room_type": "room type",
                        "check_in": "check-in date",
                        "check_out": "check-out date",
                        "guest_count": "guest count",
                    }
                    missing_text = ", ".join(labels[field] for field in missing)
                    answer = f"Booking जारी राख्न कृपया {missing_text} दिनुहोस्।"
                    return {"answer": answer, "route": "booking", "citations": citations}

                booking, invalid = validate_booking(draft)
                if booking is None:
                    invalid_text = ", ".join(str(field) for field in invalid)
                    answer = f"Booking details जाँच्न सकिएन। कृपया {invalid_text} दोहोर्याउनुहोस्।"
                    return {"answer": answer, "route": "booking", "citations": citations}

                if not draft.get("awaiting_confirmation"):
                    draft["awaiting_confirmation"] = True
                    conversation_log.set_booking_draft(thread_id, draft)
                    answer = (
                        "कृपया Booking details जाँच्नुहोस्:\n"
                        f"नाम: {booking.guest_name}\n"
                        f"Email: {booking.email}\n"
                        f"Room: {booking.room_type}\n"
                        f"Check-in: {booking.check_in}\n"
                        f"Check-out: {booking.check_out}\n"
                        f"Guests: {booking.guest_count}\n\n"
                        "Confirm गर्न 'हो' वा 'Confirm' भन्नुहोस्।"
                    )
                    return {"answer": answer, "route": "booking_confirmation", "citations": citations}

        if document_id is not None:
            citations = rag_service.retrieve(transcript, document_id, k=5)
        else:
            citations = rag_service.retrieve_all(transcript, k=5)

        citations = [
            item for item in citations
            if item.get("score", 0) >= self.MIN_CITATION_SCORE
        ]
        if citations:
            context = "\n\n".join(
                f"[{item['filename']} chunk {item['chunk_index']}]\n{item['text']}"
                for item in citations
            )
            prompt = (
                "You are Shruti, the voice concierge for Hotel Raag. "
                "Answer in Nepali using only the provided Hotel Raag context. "
                "Do not answer unrelated general knowledge or invent hotel information.\n\n"
                "Reply as a natural, concise voice message. "
                "Do not use Markdown, headings, bold text, bullet symbols, or numbered lists. "
                "Use short plain paragraphs and complete sentences.\n\n"
                f"Conversation history:\n{history_text}\n\n"
                f"Hotel Raag context:\n{context}\n\n"
                f"User: {transcript}\nAssistant:"
            )
            answer = plain_text_for_speech_and_ui(
                llm.invoke(prompt).content.strip()
            )
            return {"answer": answer, "route": "hotel_rag", "citations": citations}

        return {
            "answer": self.OUT_OF_SCOPE_ANSWER,
            "route": "out_of_scope",
            "citations": citations,
        }

orchestrator = OrchestratorService()
