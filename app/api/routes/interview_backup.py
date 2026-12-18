
import json

from fastapi import APIRouter, HTTPException

from app.models.interview_turn import (
    InterviewTurnRequest,
    InterviewTurnResponse,
)
from app.agent.graph import interview_graph
from app.db.database import get_connection

router = APIRouter(
    prefix="/api/v1/interview",
    tags=["Live Interview"],
)


@router.post("/turn", response_model=InterviewTurnResponse)
def process_interview_turn(request: InterviewTurnRequest):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Validate interview session
        session = cursor.execute(
            """
            SELECT * FROM interview_sessions
            WHERE session_id = ?
            """,
            (request.session_id,)
        ).fetchone()

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Interview session not found"
            )

        if session["status"] == "completed":
            raise HTTPException(
                status_code=400,
                detail="Interview session is already completed"
            )

        if session["status"] != "in_progress":
            raise HTTPException(
                status_code=400,
                detail="Interview has not been started"
            )

        # Get the next planned question
        next_turn = cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM interview_turns
            WHERE session_id = ?
            """,
            (request.session_id,)
        ).fetchone()["total"] + 1

        planned_question = cursor.execute(
            """
            SELECT *
            FROM interview_questions
            WHERE session_id = ? AND question_number = ?
            """,
            (request.session_id, next_turn)
        ).fetchone()

        if planned_question is None:
            raise HTTPException(
                status_code=400,
                detail="All planned interview questions have been answered"
            )

        # Validate question against the interview plan
        if request.question.strip() != planned_question["question"].strip():
            raise HTTPException(
                status_code=400,
                detail="Question does not match the current planned question"
            )

        # Run LangGraph workflow
        result = interview_graph.invoke({
            "question": planned_question["question"],
            "answer": request.answer,
            "mode": session["mode"],
            "difficulty": planned_question["difficulty"],
            "evaluation": {},
            "decision": "",
            "next_question": "",
            "turn_count": next_turn,
            "max_turns": session["total_questions"],
        })

        evaluation = result["evaluation"]

        # Determine next planned question
        following_question = cursor.execute(
            """
            SELECT question
            FROM interview_questions
            WHERE session_id = ? AND question_number = ?
            """,
            (request.session_id, next_turn + 1)
        ).fetchone()

        if following_question:
            decision = "next_question"
            next_question = following_question["question"]
        else:
            decision = "finish"
            next_question = ""

        # Save interview turn
        cursor.execute(
            """
            INSERT INTO interview_turns (
                session_id,
                turn_number,
                question,
                answer,
                correctness,
                relevance,
                completeness,
                clarity,
                overall_score,
                feedback,
                strengths,
                improvements,
                decision,
                next_question
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request.session_id,
                next_turn,
                planned_question["question"],
                request.answer,
                evaluation["correctness"],
                evaluation["relevance"],
                evaluation["completeness"],
                evaluation["clarity"],
                evaluation["overall_score"],
                evaluation["feedback"],
                json.dumps(evaluation["strengths"]),
                json.dumps(evaluation["improvements"]),
                decision,
                next_question,
            )
        )

        # Update session status
        new_status = (
            "completed" if decision == "finish"
            else "in_progress"
        )

        cursor.execute(
            """
            UPDATE interview_sessions
            SET status = ?
            WHERE session_id = ?
            """,
            (new_status, request.session_id)
        )

        connection.commit()

        return InterviewTurnResponse(
            evaluation=evaluation,
            decision=decision,
            next_question=next_question,
            turn_count=next_turn,
        )

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )

    finally:
        connection.close()
