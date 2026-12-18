
from fastapi import APIRouter, HTTPException

from app.models.evaluation import (
    AnswerEvaluationRequest,
    AnswerEvaluationResponse,
)
from app.services.llm.answer_evaluator import evaluate_answer

router = APIRouter(
    prefix="/api/v1/evaluations",
    tags=["Answer Evaluations"],
)


@router.post("/evaluate", response_model=AnswerEvaluationResponse)
def create_evaluation(request: AnswerEvaluationRequest):
    try:
        result = evaluate_answer(
            question=request.question,
            answer=request.answer,
            mode=request.mode,
        )

        return AnswerEvaluationResponse(**result)

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )
