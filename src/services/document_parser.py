"""Parse raw CV / JD text into structured schemas with the LLM."""

from langchain_core.runnables import RunnableConfig

from src.core.exceptions import ExtractionError
from src.core.llm import generate_structured, get_extraction_llm
from src.core.logger import get_logger
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements
from src.services.prompts import CV_EXTRACTION_PROMPT, JD_EXTRACTION_PROMPT

logger = get_logger(__name__)

# Guard against blowing the LLM context window with huge documents.
MAX_INPUT_CHARS = 60_000


def _prepare(text: str, kind: str) -> str:
    if not text or not text.strip():
        raise ExtractionError(f"Nội dung {kind} rỗng hoặc không đọc được")
    if len(text) > MAX_INPUT_CHARS:
        logger.warning("%s text truncated from %d to %d chars", kind, len(text), MAX_INPUT_CHARS)
        text = text[:MAX_INPUT_CHARS]
    return text


async def parse_cv(text: str, config: RunnableConfig | None = None) -> CVInformation:
    content = _prepare(text, "CV")
    prompt = CV_EXTRACTION_PROMPT.format(cv_context=content)
    cv = await generate_structured(get_extraction_llm(), prompt, CVInformation, config=config)

    if not (cv.work_experience or cv.skills or cv.education):
        logger.warning("Parsed CV has no work experience, skills or education")
    logger.info(
        "CV parsed | yoe=%s skills=%d jobs=%d",
        cv.total_yoe,
        len(cv.skills.technical_skills) if cv.skills else 0,
        len(cv.work_experience),
    )
    return cv


async def parse_jd(text: str, config: RunnableConfig | None = None) -> JDRequirements:
    content = _prepare(text, "JD")
    prompt = JD_EXTRACTION_PROMPT.format(jd_context=content)
    jd = await generate_structured(get_extraction_llm(), prompt, JDRequirements, config=config)

    if not jd.skills.all_skills():
        logger.warning("Parsed JD has no skill requirements")
    logger.info(
        "JD parsed | title=%s must_have=%d total_skills=%d",
        jd.job_title,
        len(jd.must_have_skill_names()),
        len(jd.all_required_skill_names()),
    )
    return jd
