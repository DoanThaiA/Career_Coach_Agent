import uvicorn

from src.core.config import settings


def main() -> None:
    uvicorn.run(
        "src.api.app:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.ENVIRONMENT == "development",
        log_config=None,  # use the application's logging configuration
        access_log=False,  # requests are logged by the app middleware
    )


if __name__ == "__main__":
    main()
