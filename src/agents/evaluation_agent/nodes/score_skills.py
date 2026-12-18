"""Skill matching between CV and JD.

Matching rules (in order):
1. Exact match after alias normalisation ("k8s" == "Kubernetes", "React.js" == "React").
2. Implied skills: a CV skill can imply others ("PostgreSQL" implies "SQL").
3. Token subset: every token of the JD skill appears in a CV skill
   ("AWS" matches "Amazon Web Services (AWS)", "Docker" matches "Docker Compose").
   Only applied when every JD token has >= 2 chars to avoid "R" matching "R&D".

Substring matching is deliberately NOT used: it made "Java" match "JavaScript"
and "Git" match "Digital Marketing".
"""

import re

from src.agents.evaluation_agent.state import EvaluationState

_TECH_ALIASES: dict[str, set[str]] = {
    "javascript": {"js", "javascript", "ecmascript", "es6", "es2015"},
    "typescript": {"ts", "typescript"},
    "python": {"py", "python", "python3"},
    "kubernetes": {"k8s", "kubernetes"},
    "postgresql": {"postgres", "postgresql", "psql"},
    "mongodb": {"mongo", "mongodb"},
    "elasticsearch": {"elasticsearch", "elastic search"},
    "react": {"reactjs", "react.js", "react"},
    "vue": {"vuejs", "vue.js", "vue"},
    "angular": {"angularjs", "angular.js", "angular"},
    "nextjs": {"next.js", "nextjs", "next js"},
    "nodejs": {"node.js", "nodejs", "node js", "node"},
    "fastapi": {"fast api", "fastapi"},
    "springboot": {"spring boot", "springboot", "spring-boot"},
    "dotnet": {".net", "dotnet", "dot net", "asp.net", ".net core", "asp.net core"},
    "cicd": {"ci/cd", "ci cd", "cicd", "ci-cd"},
    "mlops": {"ml ops", "mlops"},
    "llm": {"large language model", "large language models", "llm", "llms"},
    "aws": {"aws", "amazon web services"},
    "gcp": {"gcp", "google cloud", "google cloud platform"},
    "azure": {"azure", "microsoft azure"},
    "kafka": {"apache kafka", "kafka"},
    "rabbitmq": {"rabbit mq", "rabbitmq"},
    "golang": {"go", "golang"},
    "csharp": {"c#", "csharp", "c sharp"},
    "cpp": {"c++", "cpp"},
}

# CV skill → skills it implies the candidate also has.
_IMPLIED_SKILLS: dict[str, set[str]] = {
    "postgresql": {"sql"},
    "mysql": {"sql"},
    "sql server": {"sql"},
    "oracle": {"sql"},
    "typescript": {"javascript"},
    "nextjs": {"react"},
    "springboot": {"java", "spring"},
    "fastapi": {"python"},
    "django": {"python"},
    "flask": {"python"},
    "github": {"git"},
    "gitlab": {"git"},
    "bitbucket": {"git"},
}

_ALIAS_LOOKUP: dict[str, str] = {alias: canonical for canonical, aliases in _TECH_ALIASES.items() for alias in aliases}

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#.]*")

# JD skill weights → points.
WEIGHT_POINTS = {"must_have": 5, "important": 3, "nice_to_have": 1}


def canonical_skill(name: str) -> str:
    normalized = " ".join(name.lower().split())
    return _ALIAS_LOOKUP.get(normalized, normalized)


def _tokens(name: str) -> frozenset[str]:
    return frozenset(_ALIAS_LOOKUP.get(t.rstrip("."), t.rstrip(".")) for t in _TOKEN_RE.findall(canonical_skill(name)))


class SkillMatcher:
    """Pre-computes the CV side once so each JD skill lookup is cheap."""

    def __init__(self, cv_skills: set[str]):
        self._canonical: set[str] = set()
        for skill in cv_skills:
            canon = canonical_skill(skill)
            self._canonical.add(canon)
            self._canonical.update(_IMPLIED_SKILLS.get(canon, ()))
        self._token_sets = [_tokens(s) for s in self._canonical]

    def matches(self, required_skill: str) -> bool:
        if canonical_skill(required_skill) in self._canonical:
            return True
        req_tokens = _tokens(required_skill)
        if not req_tokens or any(len(t) < 2 for t in req_tokens):
            return False
        return any(req_tokens <= cv_tokens for cv_tokens in self._token_sets)


def score_skills_node(state: EvaluationState) -> dict:
    cv, jd = state["cv_parsed"], state["jd_parsed"]
    required = jd.skills.all_skills()
    if not required:
        return {"skill_score": 100.0, "matched_skills": [], "missing_skills": [], "missing_must_have_skills": []}

    matcher = SkillMatcher(cv.all_technologies())
    total = earned = 0
    matched: list[str] = []
    missing: list[str] = []
    missing_must_have: list[str] = []

    for skill in required:
        points = WEIGHT_POINTS.get(skill.weight, 1)
        total += points
        if matcher.matches(skill.name):
            earned += points
            matched.append(skill.name)
        else:
            missing.append(skill.name)
            if skill.weight == "must_have":
                missing_must_have.append(skill.name)

    return {
        "skill_score": round(earned / total * 100, 1),
        "matched_skills": matched,
        "missing_skills": missing,
        "missing_must_have_skills": missing_must_have,
    }
