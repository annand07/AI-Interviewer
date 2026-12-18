
from pathlib import Path
import asyncio
import edge_tts


class TextToSpeechService:

    def __init__(self):
        self.voice = "en-IN-PrabhatNeural"
        self.rate = "+0%"
        self.volume = "+0%"

    async def generate_audio_async(self, text: str, output_path: str) -> str:
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        if output_file.suffix.lower() != ".mp3":
            raise ValueError("Edge TTS output path must use .mp3 extension")

        try:
            communicate = edge_tts.Communicate(
                text=text.strip(),
                voice=self.voice,
                rate=self.rate,
                volume=self.volume,
            )

            await communicate.save(str(output_file))

            if not output_file.exists() or output_file.stat().st_size == 0:
                raise RuntimeError("Edge TTS audio generation failed")

            return str(output_file)

        except Exception as error:
            output_file.unlink(missing_ok=True)
            raise RuntimeError(f"Edge TTS failed: {error}") from error

    def generate_audio(self, text: str, output_path: str) -> str:
        return asyncio.run(
            self.generate_audio_async(text, output_path)
        )


tts_service = TextToSpeechService()
