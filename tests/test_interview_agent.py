import pytest

from src.agents.interview_agent.nodes.report_generator import decide
from src.agents.interview_agent.service import InterviewService
from src.core.exceptions import ConflictError, NotFoundError
from tests.conftest import FakeLLM

PLAN = {
    "topics": [
        {"topic_name": "FastAPI", "context_source": "CV", "expected_outcome": "Async"},
        {"topic_name": "Kubernetes", "context_source": "Gap", "expected_outcome": "Basics"},
    ]
}
REPORT = {
    "overall_score": 10,
    "final_decision": "Pass",
    "executive_summary": "Ổn",
    "topic_evaluations": [{"topic_name": "FastAPI", "score": 8, "feedback": "Tốt | rõ"}],
    "key_strengths": ["Async"],
    "critical_gaps": [],
    "learning_path": ["Học K8s"],
}


def fake_interviewer(score: int) -> FakeLLM:
    def respond(prompt: str):
        if "Expert Interview Planner" in prompt:
            return PLAN
        if "Trích xuất các dẫn chứng" in prompt:
            return {"key_points": ["Dùng asyncio"], "is_off_topic": False}
        if "Technical Assessor" in prompt:
            return {"score": score, "reasoning": "Thiếu ví dụ"}
        if "Technical Director" in prompt:
            return REPORT
        return "Bạn hãy kể về kinh nghiệm này?"

    return FakeLLM(respond)


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        ([8, 7, 9], (8.0, "Pass")),
        ([8, 9, 3], (6.7, "Consider")),
        ([6, 6, 5], (5.7, "Consider")),
        ([3, 3, 9], (5.0, "Fail")),
        ([4, 4, 5], (4.3, "Fail")),
        ([], (0.0, "Fail")),
    ],
)
def test_decide(scores, expected):
    assert decide(scores) == expected


async def test_full_interview_flow(install_llm, sample_cv, sample_jd):
    install_llm(fake_interviewer(score=8))
    service = InterviewService()

    session = await service.start(sample_cv, sample_jd)
    assert session.status == "interviewing"
    assert session.total_topics == 2 and session.topic_index == 0
    assert session.question

    session = await service.answer(session.thread_id, "Tôi dùng asyncio")
    assert session.status == "interviewing" and session.topic_index == 1

    session = await service.answer(session.thread_id, "Tôi biết pod, deployment")
    assert session.status == "completed"
    # Decision is computed in code (8, 8 -> Pass), not taken from the LLM.
    assert session.final_decision == "Pass" and session.overall_score == 8.0
    assert "Tốt \\| rõ" in session.report

    with pytest.raises(ConflictError):
        await service.answer(session.thread_id, "again")


async def test_low_scores_trigger_bounded_followups(install_llm, sample_cv, sample_jd):
    install_llm(fake_interviewer(score=3))
    service = InterviewService()

    session = await service.start(sample_cv, sample_jd)
    for _ in range(3):  # 1 answer + 2 follow-ups for the first topic
        assert session.topic_index == 0
        session = await service.answer(session.thread_id, "Không rõ")
    assert session.topic_index == 1


async def test_planner_failure_cancels_interview(install_llm, sample_cv, sample_jd):
    install_llm(FakeLLM(lambda _: "not json"))
    session = await InterviewService().start(sample_cv, sample_jd)
    assert session.status == "error" and "BỊ HỦY" in session.error


async def test_unknown_session():
    with pytest.raises(NotFoundError):
        await InterviewService().status("does-not-exist")
