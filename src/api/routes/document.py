import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ValidationError

from src.api.schemas import DataResponse, DocumentType, MessageResponse, TaskResponse, TaskResultResponse, TaskStatus
from src.core.config import settings
from src.core.exceptions import InvalidInputError, NotFoundError
from src.core.logger import get_logger
from src.database.mongodb import DocumentRepository, cv_repository, jd_repository
from src.schemas.cv import CVInformation
from src.schemas.jd import JDRequirements
from src.services.extract_service import SUPPORTED_EXTENSIONS

logger = get_logger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])

_CHUNK_SIZE = 1024 * 1024
_PROGRESS_STATES = {TaskStatus.STARTED.value, TaskStatus.EXTRACTING.value, TaskStatus.PARSING.value}


# ══════════════════════════════════════════════
#  Upload & task tracking
# ══════════════════════════════════════════════


async def _save_upload(file: UploadFile, ext: str) -> Path:
    """Stream the upload to disk, enforcing the size limit without loading it all in memory."""
    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    path = upload_dir / f"{uuid.uuid4().hex}{ext}"

    size = 0
    try:
        with path.open("wb") as out:
            while chunk := await file.read(_CHUNK_SIZE):
                size += len(chunk)
                if size > settings.max_file_size_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File vượt quá giới hạn {settings.MAX_FILE_SIZE_MB}MB",
                    )
                await run_in_threadpool(out.write, chunk)
    except BaseException:
        path.unlink(missing_ok=True)
        raise

    if size == 0:
        path.unlink(missing_ok=True)
        raise InvalidInputError("File rỗng")
    logger.info("Uploaded %s -> %s (%d bytes)", file.filename, path.name, size)
    return path


@router.post(
    "/upload",
    response_model=TaskResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload file và gửi vào hàng đợi xử lý",
)
async def upload_document(file: UploadFile = File(...), doc_type: DocumentType = Form(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise InvalidInputError(
            f"Định dạng '{ext or 'không xác định'}' không được hỗ trợ. "
            f"Chấp nhận: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    path = await _save_upload(file, ext)

    from worker.tasks import process_cv, process_jd

    task_fn = process_cv if doc_type == DocumentType.CV else process_jd
    try:
        task = task_fn.delay(str(path))
    except Exception as exc:
        path.unlink(missing_ok=True)
        logger.exception("Failed to enqueue processing task")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Hàng đợi xử lý tạm thời không khả dụng") from exc

    return TaskResponse(
        task_id=task.id,
        status=TaskStatus.PENDING,
        message=f"File '{file.filename}' đã được nhận và đang chờ xử lý",
    )


@router.get("/tasks/{task_id}", response_model=TaskResultResponse, summary="Kiểm tra trạng thái và kết quả task")
async def get_task_status(task_id: str):
    from worker.celery_app import celery_app

    result = celery_app.AsyncResult(task_id)
    state = result.state
    response = TaskResultResponse(task_id=task_id, status=state)

    if state == TaskStatus.SUCCESS.value:
        response.result = result.result
    elif state == TaskStatus.FAILURE.value:
        response.error = str(result.result)
    elif state in _PROGRESS_STATES and isinstance(result.info, dict):
        response.result = result.info
    return response


@router.delete("/tasks/{task_id}", summary="Hủy một task đang chờ hoặc đang chạy")
async def revoke_task(task_id: str):
    from worker.celery_app import celery_app

    await run_in_threadpool(celery_app.control.revoke, task_id, terminate=True, signal="SIGTERM")
    logger.info("Revoke requested for task %s", task_id)
    return {"task_id": task_id, "status": TaskStatus.REVOKED.value, "message": "Task đã được gửi lệnh hủy"}


# ══════════════════════════════════════════════
#  CRUD (shared implementation for CV and JD)
# ══════════════════════════════════════════════


async def _get_or_404(repo: DocumentRepository, doc_id: str, label: str) -> dict[str, Any]:
    doc = await repo.get(doc_id)
    if not doc:
        raise NotFoundError(f"{label} không tồn tại")
    return doc


async def _update(repo: DocumentRepository, schema: type[BaseModel], doc_id: str, data: dict, label: str):
    existing = await _get_or_404(repo, doc_id, label)
    # Validate the merged document so edits can never corrupt the stored schema.
    try:
        validated = schema.model_validate({**existing, **data})
    except ValidationError as exc:
        raise InvalidInputError(f"Dữ liệu {label} không hợp lệ: {exc}") from exc
    await repo.update(doc_id, validated.model_dump())
    return MessageResponse(message="Cập nhật thành công")


async def _delete(repo: DocumentRepository, doc_id: str, label: str):
    if not await repo.delete(doc_id):
        raise NotFoundError(f"{label} không tồn tại")
    return MessageResponse(message=f"Xóa {label} thành công")


@router.get("/cvs", response_model=DataResponse, summary="Lấy danh sách CV đã được xử lý")
async def list_cvs():
    items = await cv_repository.list_summaries()
    return DataResponse(data=[{"id": i["id"], "name": i["label"]} for i in items])


@router.get("/cvs/{cv_id}", response_model=DataResponse, summary="Lấy chi tiết 1 CV")
async def get_cv(cv_id: str):
    return DataResponse(data=await _get_or_404(cv_repository, cv_id, "CV"))


@router.put("/cvs/{cv_id}", response_model=MessageResponse, summary="Cập nhật chi tiết 1 CV")
async def update_cv(cv_id: str, data: dict[str, Any] = Body(...)):
    return await _update(cv_repository, CVInformation, cv_id, data, "CV")


@router.delete("/cvs/{cv_id}", response_model=MessageResponse, summary="Xóa 1 CV")
async def delete_cv(cv_id: str):
    return await _delete(cv_repository, cv_id, "CV")


@router.get("/jds", response_model=DataResponse, summary="Lấy danh sách JD đã được xử lý")
async def list_jds():
    items = await jd_repository.list_summaries()
    return DataResponse(data=[{"id": i["id"], "title": i["label"]} for i in items])


@router.get("/jds/{jd_id}", response_model=DataResponse, summary="Lấy chi tiết 1 JD")
async def get_jd(jd_id: str):
    return DataResponse(data=await _get_or_404(jd_repository, jd_id, "JD"))


@router.put("/jds/{jd_id}", response_model=MessageResponse, summary="Cập nhật chi tiết 1 JD")
async def update_jd(jd_id: str, data: dict[str, Any] = Body(...)):
    return await _update(jd_repository, JDRequirements, jd_id, data, "JD")


@router.delete("/jds/{jd_id}", response_model=MessageResponse, summary="Xóa 1 JD")
async def delete_jd(jd_id: str):
    return await _delete(jd_repository, jd_id, "JD")
