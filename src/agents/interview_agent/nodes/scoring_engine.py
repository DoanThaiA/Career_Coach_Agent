from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from src.agents.interview_agent.output_schema import TopicScoreResult
from src.agents.interview_agent.prompt import SCORING_PROMPT
from src.agents.interview_agent.state import InterviewState, current_topic, topic_key
from src.core.llm import generate_structured, get_extraction_llm
from src.core.logger import get_logger

logger = get_logger(__name__)

OFF_TOPIC_SCORE = 1


def format_conversation(messages: list) -> str:
    parts = []
    for msg in messages:
        if isinstance(msg, AIMessage):
            parts.append(f"Interviewer: {msg.content}")
        elif isinstance(msg, HumanMessage):
            parts.append(f"Ứng viên: {msg.content}")
    return "\n".join(parts) or "Không có lịch sử hội thoại."


def _with_score(state: InterviewState, key: str, score: int, reasoning: str) -> dict:
    return {
        "topic_scores": {**state.get("topic_scores", {}), key: score},
        "score_reasonings": {**state.get("score_reasonings", {}), key: reasoning},
    }


async def scoring_engine(state: InterviewState, config: RunnableConfig) -> dict:
    """Score the current topic from extracted evidence and this topic's conversation only."""
    topic = current_topic(state)
    key = topic_key(state)
    evidence = state.get("extracted_evidence", {}).get(key, {})
    key_points = evidence.get("key_points", [])

    if evidence.get("is_off_topic") and not key_points:
        logger.warning("Off-topic answer, auto-scoring %d/10 for '%s'", OFF_TOPIC_SCORE, key)
        return _with_score(
            state,
            key,
            OFF_TOPIC_SCORE,
            "Ứng viên lạc đề hoặc không cung cấp bằng chứng liên quan. Hệ thống chấm điểm tối thiểu.",
        )

    topic_messages = state.get("messages", [])[state.get("topic_start_index", 0) :]
    prompt = SCORING_PROMPT.format(
        jd_parsed=state.get("slim_jd_text") or state["jd_parsed"].model_dump_json(),
        topic_name=key,
        expected_outcome=topic.get("expected_outcome", ""),
        extracted_evidence="\n".join(f"- {p}" for p in key_points) or "Không có bằng chứng rõ ràng.",
        conversation_history=format_conversation(topic_messages),
    )
    result = await generate_structured(get_extraction_llm(), prompt, TopicScoreResult, config=config)

    logger.info("Scored '%s': %d/10", key, result.score)
    return _with_score(state, key, result.score, result.reasoning)
