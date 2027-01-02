import json
from datetime import date

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db.models import Booking
from app.schemas.hotel import BookingDetails
from app.services.llm_service import llm


EXTRACTION_PROMPT = """You extract hotel booking details for Hotel Raag.

Conversation so far:
{conversation}

Today's date is {today}.
Determine whether the most recent user message is requesting a booking or giving details for an active booking.
Set wants_booking=false if it is unrelated to booking.

Return ONLY valid JSON using exactly this format:
{{
  "wants_booking": true or false,
  "guest_name": string or null,
  "email": string or null,
  "phone": string or null,
  "room_type": "Standard" or "Deluxe" or "Suite" or null,
  "check_in": "YYYY-MM-DD" or null,
  "check_out": "YYYY-MM-DD" or null,
  "guest_count": integer or null,
  "special_requests": string or null
}}

Keep the guest's Nepali name as Nepali text.
Convert relative dates and Nepali dates to ISO YYYY-MM-DD.
Do not invent any field that is not in the conversation.
"""


def extract_booking_intent(conversation_text: str) -> dict:
    prompt = EXTRACTION_PROMPT.format(
        conversation=conversation_text,
        today=date.today().isoformat(),
    )
    response = llm.invoke(prompt)
    try:
        data = json.loads(response.content.strip())
    except json.JSONDecodeError:
        return {"wants_booking": False}
    return data


def validate_booking(details: dict) -> tuple[BookingDetails | None, list[str]]:
    try:
        booking = BookingDetails(**details)
    except ValidationError as exc:
        missing = [
            error["loc"][0]
            for error in exc.errors()
            if error["type"].startswith("missing")
        ]
        invalid = [str(error["loc"][0]) for error in exc.errors()]
        return None, missing or invalid
    return booking, []


def save_booking(db: Session, details: BookingDetails) -> tuple[bool, Booking | None]:
    existing = db.query(Booking).filter(
        Booking.email == details.email,
        Booking.check_in == details.check_in,
        Booking.check_out == details.check_out,
        Booking.room_type == details.room_type,
    ).first()
    if existing:
        return False, existing

    booking = Booking(
        guest_name=details.guest_name,
        email=details.email,
        phone=details.phone,
        room_type=details.room_type,
        check_in=details.check_in,
        check_out=details.check_out,
        guest_count=details.guest_count,
        special_requests=details.special_requests,
        status="confirmed",
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return True, booking
