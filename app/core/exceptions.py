from __future__ import annotations

from typing import Any


class AppError(Exception):
    def __init__(
        self,
        *,
        status_code: int,
        error: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error = error
        self.message = message
        self.details = details


class BadRequestError(AppError):
    """Semantically invalid request (e.g. cursor and offset used together)."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            status_code=400,
            error="bad_request",
            message=message,
            details=details,
        )


class UnauthorizedError(AppError):
    """Missing or invalid bearer token / wrong credentials."""

    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(
            status_code=401,
            error="unauthorized",
            message=message,
            details=None,
        )


class NotFoundError(AppError):
    """Resource not found (product, seller, offer)."""

    def __init__(self, message: str = "Not found", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            status_code=404,
            error="not_found",
            message=message,
            details=details,
        )


class ConflictError(AppError):
    """Conflict (e.g. duplicate resource)."""

    def __init__(self, message: str = "Conflict", details: dict[str, Any] | None = None) -> None:
        super().__init__(
            status_code=409,
            error="conflict",
            message=message,
            details=details,
        )
