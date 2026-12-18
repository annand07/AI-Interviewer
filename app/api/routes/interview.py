
import json
import sqlite3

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

        # Retrieve previous interview turns
        history = cursor.execute(
            """
            SELECT *
            FROM interview_turns
            WHERE session_id = ?
            ORDER BY turn_number DESC
            """,
            (request.session_id,)
        ).fetchall()

        actual_turn = len(history) + 1

        # Count completed planned questions
        completed_questions = sum(
            1 for turn in history
            if turn["decision"] in ("next_question", "finish")
        )

        planned_number = completed_questions + 1

        if planned_number > session["total_questions"]:
            raise HTTPException(
                status_code=400,
                detail="All planned questions have been answered"
            )

        planned_question = cursor.execute(
            """
            SELECT *
            FROM interview_questions
            WHERE session_id = ? AND question_number = ?
            """,
            (request.session_id, planned_number)
        ).fetchone()

        if planned_question is None:
            raise HTTPException(
                status_code=400,
                detail="Planned question not found"
            )

        # Count consecutive follow-ups
        follow_up_count = 0

        for turn in history:
            if turn["decision"] == "follow_up":
                follow_up_count += 1
            else:
                break

        # Determine the current question
        if history and history[0]["decision"] == "follow_up":
            current_question = history[0]["next_question"]
        else:
            current_question = planned_question["question"]

        if not current_question:
            raise HTTPException(
                status_code=400,
                detail="Current interview question is unavailable"
            )

        if request.question.strip() != current_question.strip():
            raise HTTPException(
                status_code=400,
                detail="Question does not match the current interview question"
            )

        # Run LangGraph
        result = interview_graph.invoke({
            "question": current_question,
            "answer": request.answer,
            "mode": session["mode"],
            "difficulty": planned_question["difficulty"],
            "evaluation": {},
            "decision": "",
            "next_question": "",
            "turn_count": planned_number,
            "max_turns": session["total_questions"],
            "follow_up_count": follow_up_count,
            "max_follow_ups": 2,
        })

        evaluation = result["evaluation"]
        decision = result["decision"]

        # Select the next question
        if decision == "follow_up":
            next_question = result["next_question"]

        elif decision == "next_question":
            following = cursor.execute(
                """
                SELECT question
                FROM interview_questions
                WHERE session_id = ? AND question_number = ?
                """,
                (request.session_id, planned_number + 1)
            ).fetchone()

            if following is None:
                decision = "finish"
                next_question = ""
            else:
                next_question = following["question"]

        else:
            decision = "finish"
            next_question = ""

        # Save actual interview turn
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
                actual_turn,
                current_question,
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
            turn_count=completed_questions + (0 if decision == "follow_up" else 1),
        )

    except sqlite3.IntegrityError:
        connection.rollback()
        raise HTTPException(status_code=409, detail="This answer was already recorded")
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
