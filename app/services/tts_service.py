from io import BytesIO

import soundfile as sf
from sanotts import Synthesizer


VOICE = "ne-nano"


class TTSService:
    def __init__(self):
        self.synthesizer = None

    def _load_model(self):
        if self.synthesizer is not None:
            return

        self.synthesizer = Synthesizer(voice=VOICE)

    def synthesize(self, text: str) -> bytes:
        text = text.strip()
        if not text:
            raise ValueError("TTS text cannot be empty.")

        self._load_model()

        result = self.synthesizer.synthesize(text)

        buffer = BytesIO()
        sf.write(
            buffer,
            result.audio,
            result.sample_rate,
            format="WAV",
            subtype="PCM_16",
        )
        return buffer.getvalue()


tts_service = TTSService()