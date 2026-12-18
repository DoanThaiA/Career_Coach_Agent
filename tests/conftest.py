import json
import os
from types import SimpleNamespace

# Must be set before any `src` module reads settings.
os.environ.setdefault("ENVIRONMENT", "testing")
os.environ.setdefault("COHERE_API_KEY", "test-key")
os.environ.setdefault("LANGFUSE_PUBLIC_KEY", "")
os.environ.setdefault("LANGFUSE_SECRET_KEY", "")

import pytest  # noqa: E402

from src.schemas.cv import CVInformation  # noqa: E402
from src.schemas.jd import JDRequirements  # noqa: E402


class FakeLLM:
    """Minimal async LLM stub: `responder(prompt) -> str | dict`."""

    def __init__(self, responder):
        self._responder = responder
        self.prompts: list[str] = []

    async def ainvoke(self, prompt, config=None):
        self.prompts.append(str(prompt))
        out = self._responder(str(prompt))
        return SimpleNamespace(content=out if isinstance(out, str) else json.dumps(out, ensure_ascii=False))


@pytest.fixture
def install_llm(monkeypatch):
    """Route every LLM factory in `src.core.llm` to the given FakeLLM."""
    from src.core import llm as llm_module

    def _install(fake: FakeLLM) -> FakeLLM:
        monkeypatch.setattr(llm_module, "_build_llm", lambda **_: fake)
        for factory in (llm_module.get_chat_llm, llm_module.get_extraction_llm, llm_module.get_evaluation_llm):
            factory.cache_clear()
        return fake

    yield _install
    for factory in (llm_module.get_chat_llm, llm_module.get_extraction_llm, llm_module.get_evaluation_llm):
        factory.cache_clear()


@pytest.fixture
def sample_cv() -> CVInformation:
    return CVInformation.model_validate(
        {
            "candidate_info": {"full_name": "Nguyen Van A", "email": " A@Example.com "},
            "work_experience": [
                {
                    "company": "ABC",
                    "job_title": "Backend Developer",
                    "start_date": "2020-01",
                    "end_date": "2022-01",
                    "technologies_used": ["Python", "FastAPI", "PostgreSQL"],
                },
                {
                    "company": "XYZ",
                    "job_title": "Backend Developer",
                    "start_date": "2021-06",
                    "end_date": "2023-01",
                    "technologies_used": ["Docker"],
                },
            ],
            "education": [{"institution": "HUST", "degree": "Kỹ sư CNTT"}],
            "skills": {"technical_skills": [{"name": "Java", "category": "language"}]},
        }
    )


@pytest.fixture
def sample_jd() -> JDRequirements:
    return JDRequirements.model_validate(
        {
            "job_info": {"job_title": "Backend Engineer", "seniority_level": "Senior Developer"},
            "experience_requirements": {"min_years_experience_total": 2},
            "education_requirements": {"min_degree_level": "bachelor"},
            "skills": {
                "required_technical_skills": [
                    {"name": "Python", "category": "language", "weight": "must_have"},
                    {"name": "SQL", "category": "database", "weight": "important"},
                    {"name": "Kubernetes", "category": "platform", "weight": "must_have"},
                ],
                "preferred_technical_skills": [{"name": "AWS", "category": "platform", "weight": "must_have"}],
            },
            "responsibilities": ["Build APIs"],
        }
    )
