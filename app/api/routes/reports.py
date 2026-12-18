
import json
import os
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from io import BytesIO
from xml.sax.saxutils import escape
from fastapi.responses import Response
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate

from fastapi import APIRouter, HTTPException

from app.db.database import get_connection

router = APIRouter(
    prefix="/api/v1/reports",
    tags=["Interview Reports"],
)


@router.get("/{session_id}")
def get_interview_report(session_id: str):
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Fetch interview session
        session = cursor.execute(
            """
            SELECT *
            FROM interview_sessions
            WHERE session_id = ?
            """,
            (session_id,)
        ).fetchone()

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Interview session not found"
            )

        if session["status"] != "completed":
            raise HTTPException(
                status_code=400,
                detail="Interview is not completed yet"
            )

        # Fetch all evaluated answers
        turns = cursor.execute(
            """
            SELECT *
            FROM interview_turns
            WHERE session_id = ?
            ORDER BY turn_number
            """,
            (session_id,)
        ).fetchall()

        if not turns:
            raise HTTPException(
                status_code=404,
                detail="No interview evaluations found"
            )

        # Calculate average scores
        metrics = [
            "correctness",
            "relevance",
            "completeness",
            "clarity",
            "overall_score",
        ]

        average_scores = {}

        for metric in metrics:
            scores = [turn[metric] for turn in turns]
            average_scores[metric] = round(
                sum(scores) / len(scores), 2
            )

        # Collect strengths and improvements
        all_strengths = []
        all_improvements = []
        question_wise_report = []

        for turn in turns:
            strengths = json.loads(turn["strengths"] or "[]")
            improvements = json.loads(turn["improvements"] or "[]")

            all_strengths.extend(strengths)
            all_improvements.extend(improvements)

            question_wise_report.append({
                "turn_number": turn["turn_number"],
                "question": turn["question"],
                "answer": turn["answer"],
                "overall_score": turn["overall_score"],
                "feedback": turn["feedback"],
                "strengths": strengths,
                "improvements": improvements,
            })

        planned = connection.execute("SELECT topic FROM interview_questions WHERE session_id = ? ORDER BY question_number", (session_id,)).fetchall()
        topics, index = {}, 0
        for turn in turns:
            topics.setdefault(planned[index]["topic"] if index < len(planned) else "General", []).append(turn["overall_score"])
            index += turn["decision"] != "follow_up"
        topic_scores = {k: round(sum(v) / len(v), 2) for k, v in topics.items()}
        overall = average_scores["overall_score"]
        weaknesses = [f"{m.title()} scored {average_scores[m]}/10" for m in metrics[:4] if average_scores[m] < 7]
        weaknesses += [f"Weak topic: {k} ({v}/10)" for k, v in topic_scores.items() if v < 7]

        return {
            "interview_date": session["created_at"],
            "topic_scores": topic_scores,
            "weaknesses": weaknesses,
            "final_assessment": "Strong" if overall >= 8 else "Good" if overall >= 6.5 else "Developing" if overall >= 4.5 else "Needs practice",
            "candidate_name": session["candidate_name"],
            "session_id": session_id,
            "interview_mode": session["mode"],
            "status": session["status"],
            "total_questions": session["total_questions"],
            "attempted_questions": index,
            "average_scores": average_scores,
            "strengths": list(dict.fromkeys(all_strengths)),
            "improvements": list(dict.fromkeys(all_improvements)),
            "question_wise_report": question_wise_report,
        }

    finally:
        connection.close()


@router.get("/{session_id}/pdf")
def download_report(session_id: str):
    report = get_interview_report(session_id)
    buffer, styles = BytesIO(), getSampleStyleSheet()
    font = next((f for f in (os.getenv("PDF_FONT"), "C:/Windows/Fonts/Nirmala.ttc",
                             "C:/Windows/Fonts/Nirmala.ttf",
                             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if f and os.path.exists(f)), None)
    if font:  # Helvetica cannot draw Hindi or other non-Latin text
        pdfmetrics.registerFont(TTFont("Unicode", font))
        for style in ("Title", "Heading2", "Heading3", "BodyText"):
            styles[style].fontName = "Unicode"

    story = [Paragraph("Interview Report", styles["Title"])]
    def add(text, style="BodyText"):
        story.append(Paragraph(escape(str(text)), styles[style]))
    for key in ("candidate_name", "interview_mode", "interview_date", "total_questions", "attempted_questions", "final_assessment"):
        add(f"{key.replace('_', ' ').title()}: {report[key]}")
    for title in ("average_scores", "topic_scores"):
        add(title.replace("_", " ").title(), "Heading2")
        for name, score in report[title].items():
            add(f"{name}: {score}/10")
    for title in ("strengths", "weaknesses", "improvements"):
        add(title.title(), "Heading2")
        for item in report[title]:
            add(f"- {item}")
    add("Questions and answers", "Heading2")
    for turn in report["question_wise_report"]:
        add(f"{turn['turn_number']}. {turn['question']}", "Heading3")
        add(f"Answer: {turn['answer']}")
        add(f"Score: {turn['overall_score']}/10. {turn['feedback']}")
    SimpleDocTemplate(buffer).build(story)
    return Response(buffer.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=interview-report.pdf"})
