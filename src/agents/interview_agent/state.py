import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import BaseMessage

from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements


class InterviewState(TypedDict, total=False):
    cv_parsed: CVInformation
    jd_parsed: JDRequirements

    topics: list[dict[str, Any]]
    current_topic_index: int
    # Index in `messages` where the current topic's conversation starts.
    topic_start_index: int
    messages: Annotated[list[BaseMessage], operator.add]

    extracted_evidence: dict[str, Any]
    topic_scores: dict[str, float]
    score_reasonings: dict[str, str]

    requires_followup: bool
    followup_count_per_topic: dict[str, int]

    overall_score: float | None
    final_decision: str
    report: str
    errors: list[str]

    # Compact CV/JD text cached once by the planner to save tokens on every turn.
    slim_cv_text: str
    slim_jd_text: str


def initial_state(cv: CVInformation, jd: JDRequirements) -> InterviewState:
    return {
        "cv_parsed": cv,
        "jd_parsed": jd,
        "topics": [],
        "current_topic_index": 0,
        "topic_start_index": 0,
        "messages": [],
        "extracted_evidence": {},
        "topic_scores": {},
        "score_reasonings": {},
        "requires_followup": False,
        "followup_count_per_topic": {},
        "overall_score": None,
        "final_decision": "",
        "report": "",
        "errors": [],
    }


def current_topic(state: InterviewState) -> dict[str, Any]:
    """Return the active topic or raise if the index is out of range."""
    topics = state.get("topics", [])
    idx = state.get("current_topic_index", 0)
    if idx >= len(topics):
        raise IndexError(f"Topic index {idx} out of range ({len(topics)} topics)")
    return topics[idx]


def topic_key(state: InterviewState) -> str:
    idx = state.get("current_topic_index", 0)
    return current_topic(state).get("topic_name") or f"Topic {idx + 1}"
