from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig

from src.agents.interview_agent.prompt import QUESTION_GENERATOR_PROMPT
from src.agents.interview_agent.state import InterviewState, current_topic
from src.core.llm import generate_text, get_chat_llm
from src.core.logger import get_logger

logger = get_logger(__name__)


async def question_generator(state: InterviewState, config: RunnableConfig) -> dict:
    """Ask the opening question for the current topic (graph interrupts afterwards)."""
    topic = current_topic(state)
    jd = state["jd_parsed"]

    prompt = QUESTION_GENERATOR_PROMPT.format(
        topic_name=topic["topic_name"],
        context_source=topic["context_source"],
        expected_outcome=topic["expected_outcome"],
        job_title=jd.job_title,
        level=jd.level or "mid",
    )
    question = await generate_text(get_chat_llm(), prompt, config=config)

    idx = state.get("current_topic_index", 0)
    logger.info("Asked question for topic %d/%d: %s", idx + 1, len(state["topics"]), topic["topic_name"])
    return {
        "messages": [AIMessage(content=question)],
        # The new topic's conversation starts with this question.
        "topic_start_index": len(state.get("messages", [])),
    }
