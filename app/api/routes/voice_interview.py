
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.core.config import settings
from app.services.stt_service import stt_service
from app.services.tts_service import tts_service
from app.models.interview_turn import InterviewTurnRequest
from app.api.routes.interview import process_interview_turn


router = APIRouter(
    prefix="/api/v1/interview",
    tags=["Voice Interview"],
)


@router.post("/voice-turn")
async def process_voice_turn(
    session_id: str = Form(...),
    question: str = Form(...),
    file: UploadFile = File(...),
):
    allowed_extensions = {".mp3", ".wav", ".m4a", ".webm", ".mp4"}

    extension = Path(file.filename or "").suffix.lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio format"
        )

    audio_dir = Path(settings.AUDIO_DIR)
    audio_dir.mkdir(parents=True, exist_ok=True)

    uploaded_audio_path = audio_dir / f"voice_{uuid4().hex}{extension}"

    try:
        content = await file.read()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded audio file is empty"
            )

        uploaded_audio_path.write_bytes(content)

        # Step 1: Convert voice into text using Whisper
        transcription = stt_service.transcribe(str(uploaded_audio_path))
        transcript = transcription["transcript"].strip()

        if len(transcript) < 2:
            raise HTTPException(
                status_code=400,
                detail="Could not detect a valid spoken answer"
            )

        # Step 2: Send transcript to interview evaluation workflow
        interview_request = InterviewTurnRequest(
            session_id=session_id,
            question=question,
            answer=transcript,
        )

        result = process_interview_turn(interview_request)

        # Step 3: Generate audio for the next question
        next_question_audio = None

        if result.next_question:
            question_audio_path = audio_dir / f"question_{uuid4().hex}.mp3"

            await tts_service.generate_audio_async(
    result.next_question,
    str(question_audio_path)
)

            next_question_audio = (
                f"/api/v1/interview/audio/{question_audio_path.name}"
            )

        # Step 4: Return interview result
        return {
            "transcript": transcript,
            "language": transcription["language"],
            "language_probability": transcription["language_probability"],
            "evaluation": result.evaluation,
            "decision": result.decision,
            "next_question": result.next_question,
            "next_question_audio": next_question_audio,
            "turn_count": result.turn_count,
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Voice interview failed: {str(error)}"
        )

    finally:
        await file.close()
        uploaded_audio_path.unlink(missing_ok=True)


@router.get("/audio/{filename}")
def get_question_audio(filename: str):

    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename"
        )

    if not filename.startswith("question_") or not filename.endswith(".mp3"):
        raise HTTPException(
            status_code=400,
            detail="Invalid audio filename"
        )

    audio_dir = Path(settings.AUDIO_DIR)
    audio_path = audio_dir / filename

    if not audio_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Audio file not found"
        )

    return FileResponse(
        path=audio_path,
        media_type="audio/mpeg",
        filename=filename,
    )
