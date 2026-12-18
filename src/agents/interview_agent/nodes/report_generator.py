from langchain_core.runnables import RunnableConfig

from src.agents.interview_agent.output_schema import FinalInterviewReport
from src.agents.interview_agent.prompt import REPORT_PROMPT
from src.agents.interview_agent.state import InterviewState
from src.core.llm import generate_structured, get_extraction_llm
from src.core.logger import get_logger

logger = get_logger(__name__)

PASS_AVG = 7.0
FAIL_AVG = 5.0
LOW_TOPIC_SCORE = 4

_DECISION_ICONS = {"Pass": "🟢", "Fail": "🔴", "Consider": "🟡"}


def decide(scores: list[float]) -> tuple[float, str]:
    """Deterministic verdict (same thresholds as described in REPORT_PROMPT).

    - Pass:     average >= 7.0 and no topic below 4
    - Fail:     average < 5.0 or two or more topics below 4
    - Consider: everything else
    """
    if not scores:
        return 0.0, "Fail"
    average = round(sum(scores) / len(scores), 1)
    low_topics = sum(1 for s in scores if s < LOW_TOPIC_SCORE)
    if average >= PASS_AVG and low_topics == 0:
        return average, "Pass"
    if average < FAIL_AVG or low_topics >= 2:
        return average, "Fail"
    return average, "Consider"


def _escape_cell(text: str) -> str:
    return text.replace("\n", " ").replace("|", "\\|")


def render_report(report: FinalInterviewReport, overall_score: float, decision: str) -> str:
    rows = "\n".join(
        f"| **{_escape_cell(t.topic_name)}** | {t.score}/10 | {_escape_cell(t.feedback)} |"
        for t in report.topic_evaluations
    )
    strengths = "\n".join(f"✅ {s}" for s in report.key_strengths) or "_Không có_"
    gaps = "\n".join(f"⚠️ {g}" for g in report.critical_gaps) or "_Không có_"
    learning = "\n".join(f"💡 {item}" for item in report.learning_path) or "_Không có_"

    return f"""# BÁO CÁO ĐÁNH GIÁ ỨNG VIÊN (PERFORMANCE REVIEW)

### 📊 THÔNG TIN TỔNG QUAN
- **Quyết định tuyển dụng:** {_DECISION_ICONS.get(decision, "🟡")} **{decision.upper()}**
- **Điểm đánh giá chung:** **{overall_score} / 10**

> **Nhận xét tổng quan:**
> {report.executive_summary}

---

### 📝 ĐÁNH GIÁ NĂNG LỰC CHI TIẾT
| Chủ đề Đánh giá | Điểm số | Nhận xét |
|---|:---:|---|
{rows}

---

### 🎯 PHÂN TÍCH CHUYÊN SÂU

**Những điểm sáng (Strengths):**
{strengths}

**Lỗ hổng kiến thức (Critical Gaps):**
{gaps}

---

### 🚀 LỘ TRÌNH CẢI THIỆN & HỌC TẬP (Actionable Advice)
Để đáp ứng tốt hơn yêu cầu công việc hoặc chuẩn bị cho các vòng tiếp theo, ứng viên nên tập trung vào:
{learning}
"""


async def report_generator(state: InterviewState, config: RunnableConfig) -> dict:
    scores = state.get("topic_scores", {})
    if not scores:
        return {"final_decision": "Fail", "overall_score": 0.0, "report": "Không có dữ liệu phỏng vấn để đánh giá."}

    reasonings = state.get("score_reasonings", {})
    summary = "\n\n".join(
        f"- [Chủ đề]: {topic}\n  [Điểm]: {score}/10\n  [Chi tiết]: {reasonings.get(topic, 'Không có nhận xét.')}"
        for topic, score in scores.items()
    )
    prompt = REPORT_PROMPT.format(
        jd_parsed=state.get("slim_jd_text") or state["jd_parsed"].model_dump_json(),
        evaluation_summary=summary,
    )
    report = await generate_structured(get_extraction_llm(), prompt, FinalInterviewReport, config=config)

    # The LLM writes the narrative; the score and verdict are computed in code so
    # they are consistent and reproducible.
    overall_score, decision = decide(list(scores.values()))
    if report.final_decision != decision:
        logger.info("Overriding LLM decision %s -> %s", report.final_decision, decision)

    logger.info("Interview finished: %s (%.1f/10)", decision, overall_score)
    return {
        "final_decision": decision,
        "overall_score": overall_score,
        "report": render_report(report, overall_score, decision),
    }
