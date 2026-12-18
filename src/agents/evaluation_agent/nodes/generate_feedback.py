from langchain_core.runnables import RunnableConfig

from src.agents.evaluation_agent.output_schema import FeedbackAssessment
from src.agents.evaluation_agent.prompt import GENERATE_FEEDBACK_PROMPT
from src.agents.evaluation_agent.state import EvaluationState
from src.core.llm import generate_structured, get_evaluation_llm


def _format_cv_experience(cv) -> str:
    if not cv.work_experience:
        return "Không có kinh nghiệm làm việc"
    lines = []
    for w in cv.work_experience:
        details = w.achievements or w.responsibilities
        lines.append(f"- **{w.job_title}** tại **{w.company}**: {', '.join(details)}")
    return "\n".join(lines)


def _format_list(items: list[str], empty: str) -> str:
    return "\n".join(f"- {item}" for item in items) if items else empty


async def generate_feedback_node(state: EvaluationState, config: RunnableConfig) -> dict:
    cv, jd = state["cv_parsed"], state["jd_parsed"]

    prompt = GENERATE_FEEDBACK_PROMPT.format(
        job_title=jd.job_title,
        matched_skills=", ".join(state.get("matched_skills", [])) or "Không có",
        missing_skills=", ".join(state.get("missing_skills", [])) or "Không có",
        missing_must_have_skills=", ".join(state.get("missing_must_have_skills", [])) or "Không có",
        experience_score=state.get("experience_score", 0.0),
        min_years_experience=jd.min_years_experience or 0,
        cv_total_yoe=cv.total_yoe or 0,
        education_score=state.get("education_score", 0.0),
        cv_experience=_format_cv_experience(cv),
        jd_responsibilities=_format_list(jd.responsibilities, "Không có yêu cầu công việc cụ thể"),
    )

    result = await generate_structured(get_evaluation_llm(), prompt, FeedbackAssessment, config=config)
    return {
        "qualitative_score": result.qualitative_score,
        "overall_impression": result.overall_impression,
        "strengths": result.strengths,
        "improvement_suggestions": [s.model_dump() for s in result.improvement_suggestions],
    }
