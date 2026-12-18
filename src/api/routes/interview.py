from fastapi import APIRouter

from src.agents.interview_agent.service import interview_service
from src.api.dependencies import load_cv_jd
from src.api.schemas import (
    InterviewAnswerRequest,
    InterviewResponse,
    InterviewStartByIdRequest,
    InterviewStartRequest,
)
from src.api.sse import sse_response

router = APIRouter(prefix="/interview", tags=["Interview Agent"])

_SSE_DOC = (
    "SSE events: `node_start` {node, label} · `llm_token` {token} · "
    "`done` (InterviewResponse, contains `thread_id`) · `error` {message}."
)


@router.post("/start", response_model=InterviewResponse, summary="Bắt đầu phiên phỏng vấn mới")
async def start_interview(request: InterviewStartRequest):
    return await interview_service.start(request.cv_parsed, request.jd_parsed)


@router.post("/start/stream", summary="Bắt đầu phiên phỏng vấn mới (SSE)", description=_SSE_DOC)
async def start_interview_stream(request: InterviewStartRequest):
    return sse_response(interview_service.start_stream(request.cv_parsed, request.jd_parsed))


@router.post("/start_by_id", response_model=InterviewResponse, summary="Bắt đầu phỏng vấn từ ID của CV và JD")
async def start_interview_by_id(request: InterviewStartByIdRequest):
    cv, jd = await load_cv_jd(request.cv_id, request.jd_id)
    return await interview_service.start(cv, jd)


@router.post("/start_by_id/stream", summary="Bắt đầu phỏng vấn từ ID (SSE)", description=_SSE_DOC)
async def start_interview_by_id_stream(request: InterviewStartByIdRequest):
    cv, jd = await load_cv_jd(request.cv_id, request.jd_id)
    return sse_response(interview_service.start_stream(cv, jd))


@router.post("/answer", response_model=InterviewResponse, summary="Gửi câu trả lời của ứng viên")
async def answer_question(request: InterviewAnswerRequest):
    return await interview_service.answer(request.thread_id, request.answer)


@router.post("/answer/stream", summary="Gửi câu trả lời của ứng viên (SSE)", description=_SSE_DOC)
async def answer_question_stream(request: InterviewAnswerRequest):
    return sse_response(await interview_service.answer_stream(request.thread_id, request.answer))


@router.get("/status/{thread_id}", response_model=InterviewResponse, summary="Xem trạng thái phiên phỏng vấn")
async def get_interview_status(thread_id: str):
    return await interview_service.status(thread_id)
