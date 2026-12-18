from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

import pyttsx3

router = APIRouter(
    prefix="/api/v1/tts",
    tags=["Text to Speech"],
)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/synthesize")
def synthesize_speech(request: TTSRequest):
    audio_dir = Path("data/audio")
    audio_dir.mkdir(parents=True, exist_ok=True)

    output_path = audio_dir / f"tts_{uuid4().hex}.wav"

    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 165)
        engine.setProperty("volume", 1.0)

        engine.save_to_file(request.text, str(output_path))
        engine.runAndWait()
        engine.stop()

        if not output_path.exists() or output_path.stat().st_size == 0:
            raise RuntimeError("Audio file generation failed")

        return FileResponse(
            path=output_path,
            media_type="audio/wav",
            filename="interview_question.wav",
            background=BackgroundTask(
                lambda: output_path.unlink(missing_ok=True)
            ),
        )

    except Exception as error:
        output_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail=f"Speech generation failed: {str(error)}",
        )