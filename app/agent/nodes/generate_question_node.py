from app.agent.state import InterviewState
from app.services.llm.question_generator import generate_question


def generate_question_node(state: InterviewState) -> dict:
    decision = state["decision"]

    if decision == "follow_up":
        prompt_mode = (
            f"{state['mode']} follow-up question.\n"
            f"Original question: {state['question']}\n"
            f"Candidate's answer: {state['answer']}\n"
            f"Evaluation: {state['evaluation'].get('feedback', '')}\n"
            "Ask one specific question addressing the candidate's knowledge gap. "
            "Do not repeat the original question."
        )

        return {
            "next_question": generate_question(
                mode=prompt_mode,
                difficulty=state["difficulty"],
            ),
            "follow_up_count": state.get("follow_up_count", 0) + 1,
        }

    return {
        "next_question": generate_question(
            mode=state["mode"],
            difficulty=state["difficulty"],
        ),
        "follow_up_count": 0,
    }