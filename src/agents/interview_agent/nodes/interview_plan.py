import json

from langchain_core.runnables import RunnableConfig

from src.agents.interview_agent.output_schema import InterviewPlan
from src.agents.interview_agent.prompt import INTERVIEW_PLANNER_PROMPT
from src.agents.interview_agent.state import InterviewState
from src.core.llm import generate_structured, get_extraction_llm
from src.core.logger import get_logger
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements

logger = get_logger(__name__)


def build_slim_cv(cv: CVInformation) -> str:
    """Compact CV representation (~60-70% fewer tokens than a full JSON dump)."""
    data = {
        "name": cv.full_name,
        "title": cv.summary.professional_title if cv.summary else None,
        "total_yoe": cv.total_yoe,
        "skills": [s.name for s in cv.skills.technical_skills] if cv.skills else [],
        "work_experience": [
            {
                "company": w.company,
                "title": w.job_title,
                "period": f"{w.start_date} - {w.end_date}",
                "highlights": w.achievements[:3] or w.responsibilities[:2],
                "tech": w.technologies_used[:8],
            }
            for w in cv.work_experience
        ],
        "education": [{"institution": e.institution, "degree": e.degree, "major": e.major} for e in cv.education],
        "projects": [{"name": p.name, "tech": p.technologies[:5], "role": p.role} for p in cv.projects[:3]],
    }
    return json.dumps(data, ensure_ascii=False)


def build_slim_jd(jd: JDRequirements) -> str:
    required = jd.skills.required_technical_skills
    data = {
        "title": jd.job_title,
        "level": jd.level,
        "min_yoe": jd.min_years_experience,
        "must_have_skills": [s.name for s in required if s.weight == "must_have"],
        "important_skills": [s.name for s in required if s.weight == "important"],
        "preferred_skills": [s.name for s in jd.skills.preferred_technical_skills],
        "soft_skills": jd.skills.required_soft_skills[:5],
        "responsibilities": jd.responsibilities[:8],
        "qualifications": jd.qualifications.must_have[:5] if jd.qualifications else [],
    }
    return json.dumps(data, ensure_ascii=False)


async def interview_plan(state: InterviewState, config: RunnableConfig) -> dict:
    """Build the interview outline. Any failure routes to early_rejection via `errors`."""
    cv, jd = state.get("cv_parsed"), state.get("jd_parsed")
    if not jd:
        return {"errors": ["Không tìm thấy nội dung JD"]}
    if not cv:
        return {"errors": ["Không tìm thấy nội dung CV"]}

    slim_cv, slim_jd = build_slim_cv(cv), build_slim_jd(jd)
    prompt = INTERVIEW_PLANNER_PROMPT.format(cv_context=slim_cv, jd_context=slim_jd)
    try:
        plan = await generate_structured(get_extraction_llm(), prompt, InterviewPlan, config=config)
    except Exception as exc:
        logger.exception("Failed to build interview plan")
        return {"errors": [f"Lỗi tạo đề cương phỏng vấn: {exc}"]}

    logger.info("Interview plan created with %d topics", len(plan.topics))
    return {
        "topics": [t.model_dump() for t in plan.topics],
        "current_topic_index": 0,
        "followup_count_per_topic": {},
        "slim_cv_text": slim_cv,
        "slim_jd_text": slim_jd,
        "errors": [],
    }
