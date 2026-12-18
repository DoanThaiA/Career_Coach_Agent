from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from src.agents.interview_agent.service import InterviewSession
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements

MAX_ANSWER_CHARS = 5000


class DocumentType(StrEnum):
    CV = "cv"
    JD = "jd"


class TaskStatus(StrEnum):
    PENDING = "PENDING"
    STARTED = "STARTED"
    EXTRACTING = "EXTRACTING"
    PARSING = "PARSING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    RETRY = "RETRY"
    REVOKED = "REVOKED"


class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    message: str


class TaskResultResponse(BaseModel):
    task_id: str
    status: str
    result: dict[str, Any] | None = None
    error: str | None = None


class MessageResponse(BaseModel):
    message: str


class DataResponse(BaseModel):
    data: Any


# ── Evaluation ──


class EvaluateRequest(BaseModel):
    cv_id: str = Field(..., description="ID của CV trong MongoDB")
    jd_id: str = Field(..., description="ID của JD trong MongoDB")


# ── Interview ──


class InterviewStartRequest(BaseModel):
    cv_parsed: CVInformation = Field(..., description="Dữ liệu CV đã parse")
    jd_parsed: JDRequirements = Field(..., description="Dữ liệu JD đã parse")


class InterviewStartByIdRequest(BaseModel):
    cv_id: str = Field(..., description="ID của CV trong MongoDB")
    jd_id: str = Field(..., description="ID của JD trong MongoDB")


class InterviewAnswerRequest(BaseModel):
    thread_id: str = Field(..., min_length=1, max_length=64, description="ID phiên phỏng vấn")
    answer: str = Field(..., min_length=1, max_length=MAX_ANSWER_CHARS, description="Câu trả lời của ứng viên")


# Kept as an alias for backwards compatibility with existing clients / docs.
InterviewResponse = InterviewSession


# ── Health ──


class HealthResponse(BaseModel):
    status: str
    celery_status: str
    mongo_status: str
    timestamp: datetime
