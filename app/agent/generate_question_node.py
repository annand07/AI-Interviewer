
from app.agent.state import InterviewState
from app.services.llm.question_generator import generate_question


def generate_question_node(state: InterviewState) -> dict:
    decision = state["decision"]

    if decision == "follow_up":
        prompt_mode = (
            f"{state['mode']} follow-up question based on: "
            f"{state['question']} "
            f"Candidate answer: {state['answer']}"
        )

    else:
        prompt_mode = state["mode"]

    next_question = generate_question(
        mode=prompt_mode,
        difficulty=state["difficulty"],
    )

    return {
        "next_question": next_question,
        "turn_count": state["turn_count"] + 1,
    }
