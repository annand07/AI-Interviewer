import asyncio
import uuid
import tempfile
import wave
from pathlib import Path

from livekit.agents import stt, NOT_GIVEN
from livekit.agents.utils import AudioBuffer

from app.services.stt_service import stt_service


class WhisperSTT(stt.STT):

    def __init__(self):
        super().__init__(
            capabilities=stt.STTCapabilities(
                streaming=False,
                interim_results=False,
                offline_recognize=True,
            )
        )

    @property
    def model(self):
        return "faster-whisper-tiny"

    @property
    def provider(self):
        return "local"

    async def _recognize_impl(
        self,
        buffer: AudioBuffer,
        *,
        language=NOT_GIVEN,
        conn_options,
    ) -> stt.SpeechEvent:

        frames = buffer if isinstance(buffer, list) else [buffer]

        transcript = ""
        detected_language = "en"
        probability = 0.0

        if frames:
            audio_path = None

            try:
                first_frame = frames[0]

                with tempfile.NamedTemporaryFile(
                    suffix=".wav", delete=False
                ) as temp_file:
                    audio_path = temp_file.name

                with wave.open(audio_path, "wb") as wav_file:
                    wav_file.setnchannels(first_frame.num_channels)
                    wav_file.setsampwidth(2)
                    wav_file.setframerate(first_frame.sample_rate)

                    for frame in frames:
                        if (
                            frame.sample_rate != first_frame.sample_rate
                            or frame.num_channels != first_frame.num_channels
                        ):
                            raise ValueError("Audio frame format mismatch")

                        wav_file.writeframesraw(bytes(frame.data))

                result = await asyncio.to_thread(
                    stt_service.transcribe, audio_path
                )

                transcript = result["transcript"]
                detected_language = result["language"] or "en"
                probability = result["language_probability"]

            finally:
                if audio_path:
                    Path(audio_path).unlink(missing_ok=True)

        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            request_id=uuid.uuid4().hex,
            alternatives=[
                stt.SpeechData(
                    language=detected_language,
                    text=transcript,
                    confidence=probability,
                )
            ],
        )
