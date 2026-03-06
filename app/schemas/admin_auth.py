"""Admin auth request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AdminLoginRequest(BaseModel):
    """Admin login body."""

    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class AdminLoginResponse(BaseModel):
    """Admin login success: access token and type."""

    access_token: str = Field(...)
    token_type: str = Field(default="bearer", examples=["bearer"])
