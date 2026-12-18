"""Celery tasks: extract text from an uploaded document, parse it with the LLM, store it."""

import asyncio
import time
from typing import Literal

from celery import Task
from celery.utils.log import get_task_logger

from src.core.monitoring import build_run_config
from src.database.mongodb import MongoDB, cv_repository, jd_repository
from src.services.document_parser import parse_cv, parse_jd
from src.services.extract_service import extract_text
from worker.celery_app import celery_app

logger = get_task_logger(__name__)

DocType = Literal["cv", "jd"]

# Progress states reported through `update_state` (see TaskStatus in the API schemas).
STATE_EXTRACTING = "EXTRACTING"
STATE_PARSING = "PARSING"

# ── Persistent event loop per worker process ──
# `asyncio.run()` closes its loop after each call, which breaks Motor (it binds
# to the loop it was first used on). Keep a single loop alive for the lifetime
# of the worker process instead.
_worker_loop: asyncio.AbstractEventLoop | None = None


def _run(coro):
    global _worker_loop
    if _worker_loop is None or _worker_loop.is_closed():
        _worker_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_worker_loop)
        MongoDB.reset()  # rebind the Motor client to the new loop
    return _worker_loop.run_until_complete(coro)


async def _parse_and_store(doc_type: DocType, text: str, file_path: str, task_id: str) -> str:
    config = build_run_config(session_id=task_id)
    if doc_type == "cv":
        parsed = await parse_cv(text, config=config)
        repo = cv_repository
    else:
        parsed = await parse_jd(text, config=config)
        repo = jd_repository

    data = parsed.model_dump()
    data["original_file_path"] = file_path
    data["task_id"] = task_id
    return await repo.insert(data)


def _process(task: Task, doc_type: DocType, file_path: str) -> dict:
    task_id = task.request.id
    started = time.perf_counter()
    logger.info("[%s] Processing %s: %s", task_id, doc_type.upper(), file_path)

    task.update_state(state=STATE_EXTRACTING, meta={"step": "extracting"})
    text = extract_text(file_path)

    task.update_state(state=STATE_PARSING, meta={"step": "parsing"})
    inserted_id = _run(_parse_and_store(doc_type, text, file_path, task_id))

    elapsed = round(time.perf_counter() - started, 2)
    logger.info("[%s] Done in %ss, MongoDB id=%s", task_id, elapsed, inserted_id)
    # Exceptions propagate on purpose so Celery marks the task as FAILURE.
    return {
        "status": "success",
        "task_id": task_id,
        "type": doc_type,
        "mongodb_id": inserted_id,
        "elapsed_seconds": elapsed,
    }


@celery_app.task(bind=True, name="worker.tasks.process_cv")
def process_cv(self: Task, file_path: str) -> dict:
    return _process(self, "cv", file_path)


@celery_app.task(bind=True, name="worker.tasks.process_jd")
def process_jd(self: Task, file_path: str) -> dict:
    return _process(self, "jd", file_path)
