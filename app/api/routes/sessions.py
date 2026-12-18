
from uuid import uuid4
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, status

from app.models.session import InterviewCreate, InterviewResponse
from app.db.database import get_connection
from app.services.interview_plan_service import generate_and_save_interview_plan
from app.services.tts_service import tts_service
from app.core.config import settings

router = APIRouter(
    prefix="/api/v1/sessions",
    tags=["Interview Sessions"]
)


@router.post(
    "",
    response_model=InterviewResponse,
    status_code=status.HTTP_201_CREATED
)
def create_session(request: InterviewCreate):
    session_id = str(uuid4())

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO interview_sessions (
                session_id,
                candidate_name,
                mode,
                difficulty,
                total_questions,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                request.candidate_name,
                request.mode.value,
                request.difficulty,
                request.total_questions,
                "created",
            )
        )

        connection.commit()

        return InterviewResponse(
            session_id=session_id,
            candidate_name=request.candidate_name,
            mode=request.mode,
            difficulty=request.difficulty,
            total_questions=request.total_questions,
            status="created",
        )

    except Exception as error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )

    finally:
        connection.close()


@router.get("")
def list_sessions():
    connection = get_connection()
    try:
        rows = connection.execute("SELECT * FROM interview_sessions ORDER BY created_at DESC LIMIT 100")
        return [dict(row) for row in rows]
    finally:
        connection.close()


@router.get("/{session_id}")
def get_session_history(session_id: str):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        session = cursor.execute(
            """
            SELECT * FROM interview_sessions
            WHERE session_id = ?
            """,
            (session_id,)
        ).fetchone()

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Interview session not found"
            )

        turns = cursor.execute(
            """
            SELECT * FROM interview_turns
            WHERE session_id = ?
            ORDER BY turn_number
            """,
            (session_id,)
        ).fetchall()

        history = []

        for turn in turns:
            item = dict(turn)
            item["strengths"] = json.loads(item["strengths"] or "[]")
            item["improvements"] = json.loads(item["improvements"] or "[]")
            history.append(item)

        return {
            "session": dict(session),
            "total_attempted_turns": len(history),
            "history": history,
        }

    finally:
        connection.close()


@router.post("/{session_id}/plan")
def generate_session_plan(session_id: str):
    try:
        plan = generate_and_save_interview_plan(session_id)

        return {
            "message": "Interview plan generated successfully",
            **plan,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )


@router.post("/{session_id}/start")
def start_interview(session_id: str):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        session = cursor.execute(
            """
            SELECT * FROM interview_sessions
            WHERE session_id = ?
            """,
            (session_id,)
        ).fetchone()

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Interview session not found"
            )

        if session["status"] != "created":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot start interview. Current status: {session['status']}"
            )

        questions = cursor.execute(
            """
            SELECT question_number, topic, question, difficulty
            FROM interview_questions
            WHERE session_id = ?
            ORDER BY question_number
            """,
            (session_id,)
        ).fetchall()

        if not questions:
            raise HTTPException(
                status_code=400,
                detail="Interview plan not found. Generate the plan first."
            )

        first_question = dict(questions[0])

        # Generate audio for the first question
        audio_dir = Path(settings.AUDIO_DIR)
        audio_dir.mkdir(parents=True, exist_ok=True)

        audio_filename = f"question_{uuid4().hex}.mp3"
        audio_path = audio_dir / audio_filename

        try:  # optional: live mode speaks through the agent
            tts_service.generate_audio(first_question["question"], str(audio_path))
            audio_url = f"/api/v1/interview/audio/{audio_filename}"
        except Exception:
            audio_url = None

        # Update session status
        cursor.execute(
            """
            UPDATE interview_sessions
            SET status = 'in_progress'
            WHERE session_id = ?
            """,
            (session_id,)
        )

        connection.commit()

        return {
            "message": "Interview started successfully",
            "session_id": session_id,
            "candidate_name": session["candidate_name"],
            "mode": session["mode"],
            "total_questions": len(questions),
            "current_question": first_question,
            "current_question_audio": audio_url,
            "status": "in_progress"
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Could not start interview: {str(error)}"
        )

    finally:
        connection.close()
