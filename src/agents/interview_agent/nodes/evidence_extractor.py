from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from src.agents.interview_agent.output_schema import ExtractedEvidence
from src.agents.interview_agent.prompt import EVIDENCE_EXTRACTOR_PROMPT
from src.agents.interview_agent.state import InterviewState, topic_key
from src.core.llm import generate_structured, get_extraction_llm
from src.core.logger import get_logger

logger = get_logger(__name__)


def last_question_and_answer(messages: list) -> tuple[str, str]:
    """Return the most recent (AI question, human answer) pair."""
    answer = question = None
    for msg in reversed(messages):
        if answer is None and isinstance(msg, HumanMessage):
            answer = msg.content
        elif answer is not None and isinstance(msg, AIMessage):
            question = msg.content
            break
    if not answer or not question:
        raise ValueError("Không tìm thấy cặp câu hỏi/câu trả lời hợp lệ trong lịch sử hội thoại.")
    return question, answer


async def evidence_extractor(state: InterviewState, config: RunnableConfig) -> dict:
    """Extract factual evidence from the candidate's latest answer and merge it into the topic."""
    key = topic_key(state)
    question, answer = last_question_and_answer(state.get("messages", []))

    prompt = EVIDENCE_EXTRACTOR_PROMPT.format(topic_name=key, interviewer_question=question, candidate_answer=answer)
    result = await generate_structured(get_extraction_llm(), prompt, ExtractedEvidence, config=config)

    evidence = dict(state.get("extracted_evidence", {}))
    points = [*evidence.get(key, {}).get("key_points", []), *result.key_points]
    evidence[key] = {"key_points": points, "is_off_topic": result.is_off_topic and not points}

    logger.info("Extracted %d new evidence points for '%s' (total %d)", len(result.key_points), key, len(points))
    return {"extracted_evidence": evidence}
