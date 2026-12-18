
from app.db.database import get_connection
from app.services.llm.interview_planner import create_interview_plan


def generate_and_save_interview_plan(session_id: str) -> dict:
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Fetch session details
        session = cursor.execute(
            """
            SELECT * FROM interview_sessions
            WHERE session_id = ?
            """,
            (session_id,)
        ).fetchone()

        if session is None:
            raise ValueError("Interview session not found")

        # Check whether questions are already generated
        existing_questions = cursor.execute(
            """
            SELECT * FROM interview_questions
            WHERE session_id = ?
            ORDER BY question_number
            """,
            (session_id,)
        ).fetchall()

        if existing_questions:
            return {
                "session_id": session_id,
                "total_questions": len(existing_questions),
                "questions": [dict(q) for q in existing_questions],
            }

        # Fetch uploaded resume text, if available
        resume = cursor.execute(
            """
            SELECT resume_text FROM interview_resumes
            WHERE session_id = ?
            """,
            (session_id,)
        ).fetchone()

        resume_text = resume["resume_text"] if resume else None

        if session["mode"] == "resume" and not resume_text:
            raise ValueError("Upload a resume before planning a resume interview")

        # Generate interview plan using Groq

        plan = create_interview_plan(
            candidate_name=session["candidate_name"],
            mode=session["mode"],
            difficulty=session["difficulty"],
            total_questions=session["total_questions"],
            resume_text=resume_text,
        )

        # Save generated questions
        for question in plan["questions"]:
            cursor.execute(
                """
                INSERT INTO interview_questions (
                    session_id,
                    question_number,
                    topic,
                    question,
                    difficulty
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    question["question_number"],
                    question["topic"],
                    question["question"],
                    question["difficulty"],
                )
            )

        connection.commit()

        return {
            "session_id": session_id,
            "total_questions": len(plan["questions"]),
            "questions": plan["questions"],
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
