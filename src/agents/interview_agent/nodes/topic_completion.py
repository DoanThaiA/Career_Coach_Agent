from src.agents.interview_agent.state import InterviewState
from src.core.logger import get_logger

logger = get_logger(__name__)


async def topic_completion(state: InterviewState) -> dict:
    idx = state.get("current_topic_index", 0)
    logger.info("Topic %d/%d completed", idx + 1, len(state.get("topics", [])))
    return {"current_topic_index": idx + 1, "requires_followup": False}
