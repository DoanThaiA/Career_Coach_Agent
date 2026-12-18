"""Domain exceptions.

Services raise these; the API layer maps them to HTTP status codes in
`src.api.errors`. Keeping them free of FastAPI lets the same services be used
from the Celery worker and the MCP server.
"""


class AppError(Exception):
    """Base class for expected, user-facing errors."""

    status_code: int = 500

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404


class InvalidInputError(AppError):
    status_code = 422


class ConflictError(AppError):
    status_code = 409


class ExtractionError(AppError):
    """Raised when a document could not be extracted / parsed into a schema."""

    status_code = 422


class LLMOutputError(AppError):
    """Raised when the LLM keeps returning output that cannot be parsed."""

    status_code = 502


def public_message(exc: Exception) -> str:
    """Message that is safe to show to API clients."""
    from src.core.config import settings

    if isinstance(exc, AppError):
        return exc.message
    if settings.is_production:
        return "Đã xảy ra lỗi hệ thống, vui lòng thử lại sau"
    return f"{type(exc).__name__}: {exc}"
