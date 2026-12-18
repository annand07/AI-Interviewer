
from langgraph.graph import StateGraph, START, END

from app.agent.state import InterviewState
from app.agent.nodes.evaluate_node import evaluate_node
from app.agent.nodes.decision_node import decision_node
from app.agent.nodes.generate_question_node import generate_question_node


def route_after_decision(state: InterviewState) -> str:
    return state["decision"]


def build_interview_graph():
    workflow = StateGraph(InterviewState)

    workflow.add_node("evaluate", evaluate_node)
    workflow.add_node("decide", decision_node)
    workflow.add_node("generate_question", generate_question_node)

    workflow.add_edge(START, "evaluate")
    workflow.add_edge("evaluate", "decide")

    workflow.add_conditional_edges(
        "decide",
        route_after_decision,
        {
            "follow_up": "generate_question",
            "next_question": END,
            "finish": END,
        },
    )

    workflow.add_edge("generate_question", END)

    return workflow.compile()


interview_graph = build_interview_graph()
