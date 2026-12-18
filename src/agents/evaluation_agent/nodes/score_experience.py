from src.agents.evaluation_agent.state import EvaluationState


def score_experience_node(state: EvaluationState) -> dict:
    cv, jd = state["cv_parsed"], state["jd_parsed"]
    min_years = jd.min_years_experience
    if not min_years:
        return {"experience_score": 100.0}

    cv_years = cv.total_yoe or 0.0
    score = 100.0 if cv_years >= min_years else round(cv_years / min_years * 100, 1)
    return {"experience_score": score}
