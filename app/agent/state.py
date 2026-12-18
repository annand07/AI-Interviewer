from typing import TypedDict


class InterviewState(TypedDict):
    question: str
    answer: str
    mode: str
    difficulty: int

    evaluation: dict
    decision: str
    next_question: str

    turn_count: int
    max_turns: int

    follow_up_count: int
    max_follow_ups: int