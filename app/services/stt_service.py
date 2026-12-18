
import os

from faster_whisper import WhisperModel

from app.core.config import settings


class SpeechToTextService:

    def __init__(self):
        self.model = None

    def _load(self):
        return WhisperModel(
            "tiny",
            device="cpu",
            compute_type="int8",
        )

    def transcribe(self, audio_path: str) -> dict:
        self.model = self.model or self._load()
        segments, info = self.model.transcribe(
            audio_path,
            beam_size=1,
            language=os.getenv("WHISPER_LANGUAGE") or None,
            task="transcribe",
            condition_on_previous_text=False,
            vad_filter=True,
        )

        transcript = " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()

        return {
            "transcript": transcript,
            "language": info.language,
            "language_probability": info.language_probability,
            "duration": info.duration,
        }


stt_service = SpeechToTextService()
