from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from app.services.tts_service import tts_service
from app.core.text_format import plain_text_for_speech_and_ui


tts_router = APIRouter()


class TTSRequest(BaseModel):
    text: str


@tts_router.post("/tts", response_class=Response)
async def synthesize_speech(request: TTSRequest):
    text = plain_text_for_speech_and_ui(request.text)

    if not text:
        raise HTTPException(status_code=400, detail="Text cannot be empty.")

    audio_bytes = tts_service.synthesize(text)

    return Response(
        content=audio_bytes,
        media_type="audio/wav",
    )
