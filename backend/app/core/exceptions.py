"""Centralized application exceptions and FastAPI error handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.logging import logger


class PlatformError(Exception):
    """Base error for platform operations."""

    def __init__(self, message: str, status_code: int = 400, code: str = "PLATFORM_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class DataProviderError(PlatformError):
    """Raised when an external market data provider fails or rejects a request."""

    def __init__(self, provider: str, message: str, status_code: int = 502) -> None:
        super().__init__(f"[{provider}] {message}", status_code=status_code, code="DATA_PROVIDER_ERROR")
        self.provider = provider


class RateLimitExceededError(PlatformError):
    """Raised when an adapter hits its local or remote API rate limit."""

    def __init__(self, provider: str, retry_after_seconds: float) -> None:
        super().__init__(
            f"[{provider}] Rate limit exceeded; retry after {retry_after_seconds:.1f}s",
            status_code=429,
            code="RATE_LIMIT_EXCEEDED",
        )
        self.provider = provider
        self.retry_after_seconds = retry_after_seconds


class DataValidationError(PlatformError):
    """Raised when market data fails structural or sanity validation."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=422, code="DATA_VALIDATION_ERROR")


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized JSON exception handlers to FastAPI."""

    @app.exception_handler(PlatformError)
    async def handle_platform_error(_: Request, exc: PlatformError) -> JSONResponse:
        logger.warning("%s: %s", exc.code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_SERVER_ERROR", "message": "An unexpected error occurred."}},
        )
