
from app.agent.state import InterviewState
from app.services.llm.answer_evaluator import evaluate_answer


def evaluate_node(state: InterviewState) -> dict:
    evaluation = evaluate_answer(
        question=state["question"],
        answer=state["answer"],
        mode=state["mode"],
    )

    return {
        "evaluation": evaluation,
    }

