from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from src.agents.interview_agent.prompt import FOLLOWUP_PROMPT
from src.agents.interview_agent.state import InterviewState, topic_key
from src.core.llm import generate_text, get_chat_llm
from src.core.logger import get_logger

logger = get_logger(__name__)


async def followup_generator(state: InterviewState, config: RunnableConfig) -> dict:
    """Ask a probing follow-up targeted at the weaknesses found by the scorer."""
    key = topic_key(state)
    last_answer = next((m.content for m in reversed(state.get("messages", [])) if isinstance(m, HumanMessage)), "")
    reasoning = state.get("score_reasonings", {}).get(key, "Chưa rõ chi tiết thực hành.")

    prompt = FOLLOWUP_PROMPT.format(topic_name=key, last_answer=last_answer, reasoning=reasoning)
    question = await generate_text(get_chat_llm(), prompt, config=config)

    logger.info("Asked follow-up for topic '%s'", key)
    return {"messages": [AIMessage(content=question)]}
