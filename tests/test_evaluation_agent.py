import pytest

from src.agents.evaluation_agent import service
from src.agents.evaluation_agent.graph import build_evaluation_graph
from src.agents.evaluation_agent.nodes.aggregate import compute_final_score, fit_level
from src.agents.evaluation_agent.nodes.score_education import degree_rank, score_education_node
from src.agents.evaluation_agent.nodes.score_experience import score_experience_node
from src.core.exceptions import InvalidInputError
from tests.conftest import FakeLLM

FEEDBACK = {
    "qualitative_score": 70,
    "overall_impression": "Tốt",
    "strengths": ["API"],
    "improvement_suggestions": [{"area": "Skills", "suggestion": "Học Kubernetes"}],
}


def test_graph_compiles():
    assert build_evaluation_graph() is not None


def test_experience_score(sample_cv, sample_jd):
    assert score_experience_node({"cv_parsed": sample_cv, "jd_parsed": sample_jd}) == {"experience_score": 100.0}
    sample_jd.experience_requirements.min_years_experience_total = 6
    assert score_experience_node({"cv_parsed": sample_cv, "jd_parsed": sample_jd}) == {"experience_score": 50.0}


def test_education_score(sample_cv, sample_jd):
    assert degree_rank("Thạc sĩ Khoa học máy tính") == 4
    assert score_education_node({"cv_parsed": sample_cv, "jd_parsed": sample_jd}) == {"education_score": 100.0}
    sample_jd.education_requirements.min_degree_level = "master"
    assert score_education_node({"cv_parsed": sample_cv, "jd_parsed": sample_jd}) == {"education_score": 75.0}


def test_final_score_redistributes_weights_without_degree(sample_jd):
    scores = {"skill_score": 100, "experience_score": 100, "education_score": 0, "qualitative_score": 100}
    sample_jd.education_requirements = None
    assert compute_final_score({"jd_parsed": sample_jd, **scores}) == 100.0
    assert fit_level(100) == "rất phù hợp" and fit_level(10) == "chưa phù hợp với vị trí này"


async def test_evaluate_end_to_end(install_llm, sample_cv, sample_jd):
    install_llm(FakeLLM(lambda _: FEEDBACK))

    report = await service.evaluate(sample_cv, sample_jd, "test-session")

    assert report.breakdown["qualitative_score"] == 70
    assert report.missing_must_have_skills == ["Kubernetes"]
    assert 0 < report.match_score < 100


async def test_evaluate_rejects_missing_input():
    with pytest.raises(InvalidInputError):
        service._report_from({"errors": ["Thiếu cv_parsed (schema CV)"]})
