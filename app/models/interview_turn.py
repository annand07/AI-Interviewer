
from pydantic import BaseModel, Field


class InterviewTurnRequest(BaseModel):
    session_id: str = Field(min_length=1)
    question: str = Field(min_length=5)
    answer: str = Field(min_length=2)
    mode: str = "genai"
    difficulty: int = Field(default=3, ge=1, le=5)
    turn_count: int = Field(default=1, ge=1)
    max_turns: int = Field(default=5, ge=1)


class InterviewTurnResponse(BaseModel):
    evaluation: dict
    decision: str
    next_question: str
    turn_count: int
