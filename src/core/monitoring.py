"""Langfuse tracing helpers (optional).

If Langfuse keys are not configured, every helper degrades gracefully and the
application runs without tracing.
"""

import os
from typing import Any

from langchain_core.runnables import RunnableConfig

from src.core.config import settings
from src.core.logger import get_logger

logger = get_logger(__name__)

if settings.langfuse_enabled:
    # The Langfuse SDK reads its credentials from the environment.
    os.environ.setdefault("LANGFUSE_PUBLIC_KEY", settings.LANGFUSE_PUBLIC_KEY)
    os.environ.setdefault("LANGFUSE_SECRET_KEY", settings.LANGFUSE_SECRET_KEY)
    os.environ.setdefault("LANGFUSE_HOST", settings.LANGFUSE_HOST)


def get_langfuse_handler():
    """Return a Langfuse LangChain callback handler, or None if disabled/unavailable."""
    if not settings.langfuse_enabled:
        return None
    try:
        from langfuse.langchain import CallbackHandler

        return CallbackHandler()
    except Exception as exc:  # tracing must never break the request
        logger.warning("Langfuse handler unavailable: %s", exc)
        return None


def build_run_config(session_id: str, *, thread_id: str | None = None) -> RunnableConfig:
    """Build a LangGraph/LangChain run config with optional tracing and checkpoint thread."""
    config: dict[str, Any] = {}
    if thread_id:
        config["configurable"] = {"thread_id": thread_id}

    handler = get_langfuse_handler()
    if handler:
        config["callbacks"] = [handler]
        config["metadata"] = {"langfuse_session_id": session_id}
    return config  # type: ignore[return-value]
