
from pathlib import Path

import pymupdf

from fastapi import APIRouter, UploadFile, File, HTTPException
from app.db.database import get_connection


router = APIRouter(
    prefix="/api/v1/resumes",
    tags=["Resume Upload"],
)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post("/{session_id}/upload")
async def upload_resume(
    session_id: str,
    file: UploadFile = File(...),
):
    # Validate file extension
    if Path(file.filename or "").suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF resume files are supported.",
        )

    # Read uploaded file
    file_content = await file.read()

    if not file_content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded PDF is empty.",
        )

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Resume file must be smaller than 10 MB.",
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Validate interview session
        session = cursor.execute(
            """
            SELECT session_id, status
            FROM interview_sessions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Interview session not found.",
            )

        if session["status"] != "created":
            raise HTTPException(
                status_code=400,
                detail="Resume can only be uploaded before the interview starts.",
            )

        # Do not allow resume changes after questions are planned
        existing_questions = cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM interview_questions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()["total"]

        if existing_questions > 0:
            raise HTTPException(
                status_code=400,
                detail="Resume must be uploaded before generating the interview plan.",
            )

        # Extract text from PDF
        try:
            pdf_document = pymupdf.open(
                stream=file_content,
                filetype="pdf",
            )

            try:
                resume_text = "\n".join(
                    page.get_text()
                    for page in pdf_document
                ).strip()
            finally:
                pdf_document.close()

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Could not read this PDF. Please upload a valid PDF resume.",
            )

        if len(resume_text) < 30:
            raise HTTPException(
                status_code=400,
                detail="No readable text found. Please upload a text-based PDF resume.",
            )

        # Save extracted resume text in database
        cursor.execute(
            """
            INSERT INTO interview_resumes (
                session_id,
                filename,
                resume_text
            )
            VALUES (?, ?, ?)
            ON CONFLICT(session_id)
            DO UPDATE SET
                filename = excluded.filename,
                resume_text = excluded.resume_text,
                created_at = CURRENT_TIMESTAMP
            """,
            (
                session_id,
                file.filename,
                resume_text,
            ),
        )

        connection.commit()

        return {
            "status": "success",
            "message": "Resume uploaded and processed successfully.",
            "filename": file.filename,
            "characters_extracted": len(resume_text),
        }

    except HTTPException:
        raise

    except Exception:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing the resume.",
        )

    finally:
        connection.close()
