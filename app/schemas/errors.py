"""Error response schema for API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """API error body: error code, message, optional details."""

    error: str = Field(..., description="Error code, e.g. validation_error, not_found, unauthorized")
    message: str = Field(..., description="Human-readable message")
    details: dict[str, Any] | None = Field(None, description="Optional extra details")
