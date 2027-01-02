from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.services.orchestrator_service import orchestrator
from app.services.conversation_log_service import conversation_log
from app.db.postgres import get_db

converse_router = APIRouter()

class ConverseRequest(BaseModel):
    transcript: str
    thread_id: str
    mode: str = "smart"
    document_id: int | None = None

class ConverseResponse(BaseModel):
    answer: str
    route: str
    citations: list[dict] = Field(default_factory=list)

@converse_router.post("/converse", response_model=ConverseResponse)
async def converse(request: ConverseRequest, db: Session = Depends(get_db)):
    conversation_log.log_message(request.thread_id, "user", request.transcript)
    result = orchestrator.respond(
        request.transcript,
        request.thread_id,
        db=db,
    )
    conversation_log.log_message(
        request.thread_id,
        "assistant",
        result["answer"],
        result["route"],
        result.get("citations"),
    )
    return ConverseResponse(**result)

@converse_router.get("/conversations")
async def list_conversations():
    return conversation_log.list_threads()

@converse_router.get("/conversations/{thread_id}")
async def get_conversation(thread_id: str):
    return conversation_log.get_thread_messages(thread_id)