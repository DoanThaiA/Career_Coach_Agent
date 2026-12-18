import pytest

from src.agents.evaluation_agent.nodes.score_skills import SkillMatcher, score_skills_node


@pytest.mark.parametrize(
    ("cv_skills", "required", "expected"),
    [
        ({"javascript"}, "Java", False),
        ({"java"}, "JavaScript", False),
        ({"digital marketing"}, "Git", False),
        ({"c"}, "C++", False),
        ({"r&d"}, "R", False),
        ({"k8s"}, "Kubernetes", True),
        ({"react.js"}, "React", True),
        ({"postgres"}, "PostgreSQL", True),
        ({"postgresql"}, "SQL", True),
        ({"github"}, "Git", True),
        ({"amazon web services (aws)"}, "AWS", True),
        ({"docker compose"}, "Docker", True),
    ],
)
def test_skill_matcher(cv_skills, required, expected):
    assert SkillMatcher(cv_skills).matches(required) is expected


def test_score_skills_node(sample_cv, sample_jd):
    result = score_skills_node({"cv_parsed": sample_cv, "jd_parsed": sample_jd})

    assert result["matched_skills"] == ["Python", "SQL"]
    assert result["missing_must_have_skills"] == ["Kubernetes"]
    # Python(5) + SQL(3) out of Python(5) + SQL(3) + Kubernetes(5) + AWS(1)
    assert result["skill_score"] == round(8 / 14 * 100, 1)
