from operator import add
from typing import Annotated, TypedDict

from src.agents.evaluation_agent.output_schema import EvaluationReport
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements


class EvaluationState(TypedDict, total=False):
    # Input
    cv_parsed: CVInformation
    jd_parsed: JDRequirements
    errors: Annotated[list[str], add]

    # Rule-based scores (computed in parallel branches)
    skill_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    missing_must_have_skills: list[str]
    experience_score: float
    education_score: float

    # LLM feedback
    qualitative_score: float
    overall_impression: str
    strengths: list[str]
    improvement_suggestions: list[dict]

    # Output
    final_score: float
    eval_report: EvaluationReport
