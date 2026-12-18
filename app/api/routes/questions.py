from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.llm.question_generator import generate_question

router = APIRouter(
    prefix="/api/v1/questions",
    tags=["Interview Questions"]
)


class QuestionRequest(BaseModel):
    mode: str
    difficulty: int = Field(ge=1, le=5)


class QuestionResponse(BaseModel):
    question: str


@router.post("/generate", response_model=QuestionResponse)
def create_question(request: QuestionRequest):
    try:
        question = generate_question(
            mode=request.mode,
            difficulty=request.difficulty
        )

        return QuestionResponse(question=question)

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
