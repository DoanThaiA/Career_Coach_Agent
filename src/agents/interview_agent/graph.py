from functools import lru_cache

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from src.agents.interview_agent.nodes import (
    early_rejection,
    evidence_extractor,
    followup_decision,
    followup_generator,
    interview_plan,
    question_generator,
    report_generator,
    scoring_engine,
    topic_completion,
)
from src.agents.interview_agent.state import InterviewState
from src.core.config import settings
from src.core.logger import get_logger

logger = get_logger(__name__)

# The graph pauses after these nodes to wait for the candidate's answer.
INTERRUPT_NODES = ("question_generator_node", "followup_generator_node")


def route_after_planner(state: InterviewState) -> str:
    return "early_rejection_node" if state.get("errors") else "question_generator_node"


def route_after_decision(state: InterviewState) -> str:
    return "followup_generator_node" if state.get("requires_followup") else "topic_completion_node"


def route_after_topic(state: InterviewState) -> str:
    if state.get("current_topic_index", 0) < len(state.get("topics", [])):
        return "question_generator_node"
    return "report_generator_node"


def build_interview_graph(checkpointer: BaseCheckpointSaver | None = None):
    workflow = StateGraph(InterviewState)

    workflow.add_node("interview_plan_node", interview_plan)
    workflow.add_node("early_rejection_node", early_rejection)
    workflow.add_node("question_generator_node", question_generator)
    workflow.add_node("evidence_extractor_node", evidence_extractor)
    workflow.add_node("scoring_engine_node", scoring_engine)
    workflow.add_node("followup_decision_node", followup_decision)
    workflow.add_node("followup_generator_node", followup_generator)
    workflow.add_node("topic_completion_node", topic_completion)
    workflow.add_node("report_generator_node", report_generator)

    workflow.set_entry_point("interview_plan_node")
    workflow.add_conditional_edges(
        "interview_plan_node", route_after_planner, ["early_rejection_node", "question_generator_node"]
    )
    workflow.add_edge("early_rejection_node", END)

    # question → (interrupt: candidate answers) → extract → score → decide
    workflow.add_edge("question_generator_node", "evidence_extractor_node")
    workflow.add_edge("evidence_extractor_node", "scoring_engine_node")
    workflow.add_edge("scoring_engine_node", "followup_decision_node")
    workflow.add_conditional_edges(
        "followup_decision_node", route_after_decision, ["followup_generator_node", "topic_completion_node"]
    )
    workflow.add_edge("followup_generator_node", "evidence_extractor_node")
    workflow.add_conditional_edges(
        "topic_completion_node", route_after_topic, ["question_generator_node", "report_generator_node"]
    )
    workflow.add_edge("report_generator_node", END)

    return workflow.compile(
        checkpointer=checkpointer or MemorySaver(),
        interrupt_after=list(INTERRUPT_NODES),
    )


@lru_cache(maxsize=1)
def get_interview_graph():
    if settings.is_production:
        logger.warning(
            "Interview sessions use an in-memory checkpointer: they are lost on restart and "
            "not shared between API workers. Run a single worker or plug in a persistent checkpointer."
        )
    graph = build_interview_graph()
    logger.info("Interview graph compiled")
    return graph
