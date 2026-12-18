from enum import Enum
from pydantic import BaseModel, Field


class InterviewMode(str, Enum):
    PYTHON = "python"
    GENAI = "genai"
    TECHNICAL = "technical"
    HR = "hr"
    RESUME = "resume"


class InterviewCreate(BaseModel):
    candidate_name: str = Field(min_length=2, max_length=100)
    mode: InterviewMode
    difficulty: int = Field(default=3, ge=1, le=5)
    total_questions: int = Field(default=10, ge=1, le=30)


class InterviewResponse(BaseModel):
    session_id: str
    candidate_name: str
    mode: InterviewMode
    difficulty: int
    total_questions: int
    status: str
