from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator


class BookingCreate(BaseModel):
    guest_name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=255)
    phone: str | None = Field(default=None, max_length=30)
    room_type: str = Field(min_length=1, max_length=100)
    check_in: date
    check_out: date
    guest_count: int = Field(gt=0, le=20)
    special_requests: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_stay_dates(self):
        if self.check_out <= self.check_in:
            raise ValueError("check_out must be after check_in")
        return self


class BookingDetails(BookingCreate):
    pass


class BookingResponse(BookingCreate):
    id: int
    status: str
    created_at: datetime


class SupportTicketCreate(BaseModel):
    guest_name: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=255)
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=2000)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    thread_id: str | None = Field(default=None, max_length=100)


class SupportTicketResponse(SupportTicketCreate):
    id: int
    status: str
    created_at: datetime
