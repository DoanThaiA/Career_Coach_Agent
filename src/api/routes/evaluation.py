from fastapi import APIRouter

from src.agents.evaluation_agent import service
from src.api.dependencies import load_cv_jd
from src.api.schemas import EvaluateRequest
from src.api.sse import sse_response
from src.core.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/evaluation", tags=["Evaluation"])


def _session_id(request: EvaluateRequest) -> str:
    return f"eval_{request.cv_id}_{request.jd_id}"


@router.post("/evaluate", summary="Đánh giá mức độ phù hợp CV với JD (JSON)")
async def evaluate_candidate(request: EvaluateRequest):
    logger.info("Evaluating CV %s against JD %s", request.cv_id, request.jd_id)
    cv, jd = await load_cv_jd(request.cv_id, request.jd_id)
    report = await service.evaluate(cv, jd, _session_id(request))
    return {"status": "success", "data": report.model_dump()}


@router.post("/evaluate/stream", summary="Đánh giá CV với JD (SSE Streaming)")
async def evaluate_candidate_stream(request: EvaluateRequest):
    """SSE events: `node_start` {node, label} · `llm_token` {token} · `done` {status, data} · `error` {message}."""
    cv, jd = await load_cv_jd(request.cv_id, request.jd_id)
    return sse_response(service.evaluate_stream(cv, jd, _session_id(request)))
