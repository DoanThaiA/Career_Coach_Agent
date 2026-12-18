"""Application settings, loaded from environment variables / `.env`.

Every setting has a safe default so the app (and the test suite) can be
imported without a `.env` file. Secrets such as `COHERE_API_KEY` default to an
empty string and are validated lazily at the point they are used.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── App ──
    ENVIRONMENT: Literal["development", "testing", "staging", "production"] = "development"
    LOG_LEVEL: str = "INFO"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    # Comma-separated list, e.g. "https://app.example.com,https://admin.example.com"
    CORS_ORIGINS: str = "*"

    # ── LLM (Cohere) ──
    COHERE_API_KEY: str = ""
    LLM_MODEL: str = "command-r-plus"
    LLM_MAX_TOKENS: int = 4096
    LLM_MAX_RETRIES: int = 3
    LLM_TIMEOUT_SECONDS: float = 120.0

    # ── Infrastructure ──
    MONGO_URI: str = "mongodb://localhost:27017"
    MONGO_DB_NAME: str = "recruitment_db"
    RABBITMQ_URL: str = "amqp://guest:guest@localhost:5672//"
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Observability (optional) ──
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "http://localhost:3000"

    # ── Uploads ──
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE_MB: int = 10

    # ── Celery ──
    TASK_SOFT_TIME_LIMIT: int = 600
    TASK_TIME_LIMIT: int = 660
    TASK_RESULT_EXPIRES: int = 86400

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT in ("staging", "production")

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.LANGFUSE_PUBLIC_KEY and self.LANGFUSE_SECRET_KEY)

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
