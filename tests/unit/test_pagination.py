"""Unit tests for cursor pagination (encode/decode)."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timezone
from uuid import UUID

from app.core.pagination import decode_cursor, encode_cursor


def test_encode_decode_cursor_roundtrip() -> None:
    """Encode then decode returns same (created_at, id); decode always yields naive UTC."""
    created_at = datetime(2026, 3, 6, 12, 0, 0, tzinfo=timezone.utc)
    id_ = UUID("12345678-1234-5678-1234-567812345678")
    encoded = encode_cursor(created_at, id_)
    assert isinstance(encoded, str)
    decoded = decode_cursor(encoded)
    assert decoded is not None
    # Decode returns naive UTC to match DB column type
    expected_naive = created_at.replace(tzinfo=None)
    assert decoded[0] == expected_naive
    assert decoded[1] == id_


def test_decode_cursor_invalid_returns_none() -> None:
    """Invalid or malformed cursor returns None."""
    assert decode_cursor("not-base64!!!") is None
    assert decode_cursor("") is None
    bad_payload = base64.urlsafe_b64encode(
        json.dumps({"id": "x"}).encode()
    ).decode()
    assert decode_cursor(bad_payload) is None
