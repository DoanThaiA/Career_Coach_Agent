"""CV ↔ JD evaluation orchestration."""

from collections.abc import AsyncIterator
from typing import Any

from src.agents.evaluation_agent.graph import get_evaluation_graph
from src.agents.evaluation_agent.output_schema import EvaluationReport
from src.agents.evaluation_agent.state import EvaluationState
from src.core.exceptions import InvalidInputError, public_message
from src.core.logger import get_logger
from src.core.monitoring import build_run_config
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements

logger = get_logger(__name__)

NODE_LABELS = {
    "check_extraction": "🔎 Đang kiểm tra dữ liệu đầu vào…",
    "score_skills": "🛠️ Đang chấm điểm kỹ năng…",
    "score_experience": "💼 Đang chấm điểm kinh nghiệm…",
    "score_education": "🎓 Đang chấm điểm học vấn…",
    "generate_feedback": "💡 Đang tạo nhận xét chi tiết (LLM)…",
    "aggregate_score": "📊 Đang tổng hợp điểm…",
    "build_output": "📄 Đang hoàn thiện báo cáo…",
}


def _initial_state(cv: CVInformation, jd: JDRequirements) -> EvaluationState:
    return {"cv_parsed": cv, "jd_parsed": jd, "errors": []}


def _report_from(state: dict[str, Any]) -> EvaluationReport:
    if state.get("errors"):
        raise InvalidInputError(f"Dữ liệu đầu vào không hợp lệ: {state['errors']}")
    report = state.get("eval_report")
    if report is None:
        raise RuntimeError("Evaluation graph finished without producing a report")
    return report


async def evaluate(cv: CVInformation, jd: JDRequirements, session_id: str) -> EvaluationReport:
    result = await get_evaluation_graph().ainvoke(_initial_state(cv, jd), build_run_config(session_id))
    return _report_from(result)


async def evaluate_stream(cv: CVInformation, jd: JDRequirements, session_id: str) -> AsyncIterator[dict[str, Any]]:
    """Yield `{type, data}` events: node_start, llm_token, done, error."""
    graph = get_evaluation_graph()
    final_state: dict[str, Any] | None = None
    try:
        async for event in graph.astream_events(_initial_state(cv, jd), build_run_config(session_id), version="v2"):
            kind, name = event["event"], event.get("name", "")
            if kind == "on_chain_start" and name in NODE_LABELS:
                yield {"type": "node_start", "data": {"node": name, "label": NODE_LABELS[name]}}
            elif kind == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                if chunk is not None and chunk.content:
                    yield {"type": "llm_token", "data": {"token": chunk.content}}
            elif kind == "on_chain_end" and name == "LangGraph":
                final_state = event.get("data", {}).get("output")

        if final_state is None:
            raise RuntimeError("Không nhận được kết quả từ graph")
        report = _report_from(final_state)
        yield {"type": "done", "data": {"status": "success", "data": report.model_dump()}}
    except Exception as exc:
        logger.exception("Evaluation stream failed (%s)", session_id)
        yield {"type": "error", "data": {"message": public_message(exc)}}
