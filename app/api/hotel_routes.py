from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models import Booking, SupportTicket
from app.db.postgres import get_db
from app.schemas.hotel import (
    BookingCreate,
    BookingResponse,
    SupportTicketCreate,
    SupportTicketResponse,
)


hotel_router = APIRouter(prefix="/hotel", tags=["hotel"])


@hotel_router.post("/bookings", response_model=BookingResponse, status_code=201)
async def create_booking(request: BookingCreate, db: Session = Depends(get_db)):
    booking = Booking(
        guest_name=request.guest_name,
        email=request.email,
        phone=request.phone,
        room_type=request.room_type,
        check_in=request.check_in,
        check_out=request.check_out,
        guest_count=request.guest_count,
        special_requests=request.special_requests,
        status="confirmed",
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


@hotel_router.get("/bookings", response_model=list[BookingResponse])
async def list_bookings(db: Session = Depends(get_db)):
    return db.query(Booking).order_by(Booking.created_at.desc()).all()


@hotel_router.get("/bookings/{booking_id}", response_model=BookingResponse)
async def get_booking(booking_id: int, db: Session = Depends(get_db)):
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    return booking


@hotel_router.post("/tickets", response_model=SupportTicketResponse, status_code=201)
async def create_ticket(request: SupportTicketCreate, db: Session = Depends(get_db)):
    ticket = SupportTicket(
        guest_name=request.guest_name,
        email=request.email,
        subject=request.subject,
        message=request.message,
        priority=request.priority,
        status="open",
        thread_id=request.thread_id,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@hotel_router.get("/tickets", response_model=list[SupportTicketResponse])
async def list_tickets(db: Session = Depends(get_db)):
    return db.query(SupportTicket).order_by(
        SupportTicket.created_at.desc()
    ).all()
