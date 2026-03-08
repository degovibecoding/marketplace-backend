"""Cursor-based pagination: encode/decode for (created_at, id) ordering."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID


def _to_naive_utc(dt: datetime) -> datetime:
    """Normalize to naive UTC to match TIMESTAMP WITHOUT TIME ZONE and avoid naive/aware mismatch."""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def encode_cursor(created_at: datetime, id_: UUID) -> str:
    """Encode cursor as base64 JSON for (created_at desc, id desc) pagination."""
    payload = {
        "created_at": _to_naive_utc(created_at).isoformat(),
        "id": str(id_),
    }
    return base64.urlsafe_b64encode(json.dumps(payload, sort_keys=True).encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, UUID] | None:
    """Decode cursor; returns (created_at, id) as naive UTC, or None if invalid."""
    try:
        raw = base64.urlsafe_b64decode(cursor.encode())
        data: dict[str, Any] = json.loads(raw.decode())
        created_at = datetime.fromisoformat(data["created_at"])
        id_ = UUID(data["id"])
        return (_to_naive_utc(created_at), id_)
    except (ValueError, KeyError, TypeError):
        return None
