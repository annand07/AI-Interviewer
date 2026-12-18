
from pydantic import BaseModel, Field

class AnswerEvaluationRequest(BaseModel):
    question: str = Field(min_length=5)
    answer: str = Field(min_length=2)
    mode: str = "genai"

class AnswerEvaluationResponse(BaseModel):
    correctness: int = Field(ge=0, le=10)
    relevance: int = Field(ge=0, le=10)
    completeness: int = Field(ge=0, le=10)
    clarity: int = Field(ge=0, le=10)
    overall_score: float = Field(ge=0, le=10)
    feedback: str
    strengths: list[str]
    improvements: list[str]