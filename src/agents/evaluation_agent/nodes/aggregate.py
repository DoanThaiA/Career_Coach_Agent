from src.agents.evaluation_agent.output_schema import EvaluationReport
from src.agents.evaluation_agent.state import EvaluationState

WEIGHTS = {"skill": 0.40, "experience": 0.25, "education": 0.15, "qualitative": 0.20}
# Used when the JD has no degree requirement: education weight is redistributed.
WEIGHTS_NO_DEGREE = {"skill": 0.50, "experience": 0.30, "education": 0.0, "qualitative": 0.20}

FIT_LEVELS = (
    (80, "rất phù hợp"),
    (60, "khá phù hợp"),
    (40, "cần cải thiện thêm"),
    (0, "chưa phù hợp với vị trí này"),
)


def compute_final_score(state: EvaluationState) -> float:
    weights = WEIGHTS if state["jd_parsed"].requires_degree else WEIGHTS_NO_DEGREE
    total = sum(state.get(f"{key}_score", 0.0) * w for key, w in weights.items())
    return round(total, 1)


def fit_level(score: float) -> str:
    return next(label for threshold, label in FIT_LEVELS if score >= threshold)


def aggregate_score_node(state: EvaluationState) -> dict:
    return {"final_score": compute_final_score(state)}


def build_output_node(state: EvaluationState) -> dict:
    score = state.get("final_score", 0.0)
    report = EvaluationReport(
        match_score=score,
        fit_level=fit_level(score),
        breakdown={
            "skill_score": state.get("skill_score", 0.0),
            "experience_score": state.get("experience_score", 0.0),
            "education_score": state.get("education_score", 0.0),
            "qualitative_score": state.get("qualitative_score", 0.0),
        },
        matched_skills=state.get("matched_skills", []),
        missing_skills=state.get("missing_skills", []),
        missing_must_have_skills=state.get("missing_must_have_skills", []),
        overall_impression=state.get("overall_impression", ""),
        strengths=state.get("strengths", []),
        improvement_suggestions=state.get("improvement_suggestions", []),
    )
    return {"eval_report": report}
