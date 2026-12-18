from app.agent.state import InterviewState


def decision_node(state: InterviewState) -> dict:
    evaluation = state["evaluation"]
    score = evaluation["overall_score"]

    follow_up_count = state.get("follow_up_count", 0)
    max_follow_ups = state.get("max_follow_ups", 2)

    if score < 7 and follow_up_count < max_follow_ups:
        decision = "follow_up"

    elif state["turn_count"] >= state["max_turns"]:
        decision = "finish"

    else:
        decision = "next_question"

    return {
        "decision": decision
    }