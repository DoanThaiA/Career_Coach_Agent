from src.agents.evaluation_agent.state import EvaluationState

DEGREE_RANK = {"none": 0, "high_school": 1, "associate": 2, "bachelor": 3, "master": 4, "phd": 5}

# Keywords found in free-text degree names → rank. Longer keywords first is not
# required because we take the max rank across all matches.
_DEGREE_KEYWORDS = {
    "phd": 5,
    "ph.d": 5,
    "tiến sĩ": 5,
    "doctorate": 5,
    "master": 4,
    "thạc sĩ": 4,
    "m.s": 4,
    "msc": 4,
    "m.sc": 4,
    "m.a": 4,
    "mba": 4,
    "bachelor": 3,
    "cử nhân": 3,
    "kỹ sư": 3,
    "engineer": 3,
    "b.s": 3,
    "bsc": 3,
    "b.sc": 3,
    "b.a": 3,
    "associate": 2,
    "cao đẳng": 2,
    "college": 2,
    "high school": 1,
    "trung học": 1,
}


def degree_rank(degree: str | None) -> int:
    if not degree:
        return 0
    lower = degree.lower()
    return max((rank for kw, rank in _DEGREE_KEYWORDS.items() if kw in lower), default=0)


def score_education_node(state: EvaluationState) -> dict:
    cv, jd = state["cv_parsed"], state["jd_parsed"]
    if not jd.requires_degree:
        return {"education_score": 100.0}

    required_rank = DEGREE_RANK[jd.education_requirements.min_degree_level]
    cv_rank = max((degree_rank(e.degree) for e in cv.education), default=0)
    score = 100.0 if cv_rank >= required_rank else round(cv_rank / required_rank * 100, 1)
    return {"education_score": score}
