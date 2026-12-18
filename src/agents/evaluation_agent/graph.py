from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from src.agents.evaluation_agent.nodes import (
    aggregate_score_node,
    build_output_node,
    generate_feedback_node,
    score_education_node,
    score_experience_node,
    score_skills_node,
    validate_input,
)
from src.agents.evaluation_agent.state import EvaluationState
from src.core.logger import get_logger

logger = get_logger(__name__)

SCORE_NODES = ("score_skills", "score_experience", "score_education")


def route_after_validation(state: EvaluationState) -> list[str] | str:
    """Fan out to the three rule-based scorers, or stop if the input is invalid."""
    return END if state.get("errors") else list(SCORE_NODES)


def build_evaluation_graph():
    graph = StateGraph(EvaluationState)

    graph.add_node("check_extraction", validate_input)
    graph.add_node("score_skills", score_skills_node)
    graph.add_node("score_experience", score_experience_node)
    graph.add_node("score_education", score_education_node)
    graph.add_node("generate_feedback", generate_feedback_node)
    graph.add_node("aggregate_score", aggregate_score_node)
    graph.add_node("build_output", build_output_node)

    graph.add_edge(START, "check_extraction")
    graph.add_conditional_edges("check_extraction", route_after_validation, [*SCORE_NODES, END])
    # Join: feedback runs once all three scorers have finished.
    graph.add_edge(list(SCORE_NODES), "generate_feedback")
    graph.add_edge("generate_feedback", "aggregate_score")
    graph.add_edge("aggregate_score", "build_output")
    graph.add_edge("build_output", END)

    return graph.compile()


@lru_cache(maxsize=1)
def get_evaluation_graph():
    graph = build_evaluation_graph()
    logger.info("Evaluation graph compiled")
    return graph
