
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.services.stt_service import stt_service
from app.core.config import settings

router = APIRouter(
    prefix="/api/v1/audio",
    tags=["Audio Processing"],
)


@router.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    allowed_extensions = {".mp3", ".wav", ".m4a", ".mp4", ".webm"}

    extension = Path(file.filename or "").suffix.lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio format"
        )

    audio_dir = Path(settings.AUDIO_DIR)
    audio_dir.mkdir(parents=True, exist_ok=True)

    audio_path = audio_dir / f"uploaded_{Path(file.filename).name}"

    try:
        content = await file.read()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded audio file is empty"
            )

        audio_path.write_bytes(content)

        result = stt_service.transcribe(str(audio_path))

        return {
            "filename": file.filename,
            "transcript": result["transcript"],
            "language": result["language"],
            "language_probability": result["language_probability"],
            "duration": result["duration"],
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Transcription failed: {str(error)}"
        )

    finally:
        await file.close()
        if audio_path.exists():
            audio_path.unlink()
