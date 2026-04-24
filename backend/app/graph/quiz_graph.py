from langgraph.graph import END, StateGraph

from app.agents.evaluator_agent import evaluator_agent, extend_explanation_agent
from app.agents.question_agent import question_agent
from app.agents.reporter_agent import reporter_agent
from app.graph.state import QuizState


def _route_after_evaluation(state: QuizState) -> str:
    if state.is_finished:
        return "reporter"
    return END


def _route_after_questions(state: QuizState) -> str:
    if state.error:
        return END
    return END  # Questions generated — wait for user answers via API


def build_quiz_graph() -> StateGraph:
    graph = StateGraph(QuizState)

    graph.add_node("question_agent", question_agent)
    graph.add_node("evaluator_agent", evaluator_agent)
    graph.add_node("extend_agent", extend_explanation_agent)
    graph.add_node("reporter_agent", reporter_agent)

    graph.set_entry_point("question_agent")
    graph.add_edge("question_agent", END)

    graph.add_conditional_edges(
        "evaluator_agent",
        _route_after_evaluation,
        {"reporter": "reporter_agent", END: END},
    )
    graph.add_edge("extend_agent", END)
    graph.add_edge("reporter_agent", END)

    return graph.compile()


quiz_graph = build_quiz_graph()
