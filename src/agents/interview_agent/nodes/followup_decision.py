from src.agents.interview_agent.state import InterviewState, topic_key
from src.core.logger import get_logger

logger = get_logger(__name__)

# Ask a follow-up when the topic score is below this threshold...
FOLLOWUP_SCORE_THRESHOLD = 6
# ...but never more than this many times per topic.
MAX_FOLLOWUP_PER_TOPIC = 2


async def followup_decision(state: InterviewState) -> dict:
    key = topic_key(state)
    score = state.get("topic_scores", {}).get(key, 0)
    counts = dict(state.get("followup_count_per_topic", {}))
    asked = counts.get(key, 0)

    need_followup = score < FOLLOWUP_SCORE_THRESHOLD and asked < MAX_FOLLOWUP_PER_TOPIC
    if need_followup:
        counts[key] = asked + 1
        logger.info("Topic '%s' scored %s/10, follow-up %d/%d", key, score, asked + 1, MAX_FOLLOWUP_PER_TOPIC)
    else:
        logger.info("Topic '%s' closed with score %s/10 after %d follow-up(s)", key, score, asked)

    return {"requires_followup": need_followup, "followup_count_per_topic": counts}
