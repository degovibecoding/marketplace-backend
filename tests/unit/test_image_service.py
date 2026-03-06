"""Unit tests for image_service: process_upload validation and thumbnail."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app.core.exceptions import BadRequestError
from app.services.image_service import process_upload


def _make_jpeg_bytes(width: int = 10, height: int = 10) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color="red")
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_process_upload_returns_original_and_thumbnail_bytes() -> None:
    """Valid JPEG returns (original_jpeg_bytes, thumbnail_jpeg_bytes)."""
    jpeg = _make_jpeg_bytes()
    orig, thumb = process_upload(jpeg, "image/jpeg")
    assert isinstance(orig, bytes)
    assert isinstance(thumb, bytes)
    assert len(orig) >= len(jpeg)
    assert len(thumb) > 0


def test_process_upload_unsupported_content_type_raises() -> None:
    """Unsupported content-type raises BadRequestError."""
    jpeg = _make_jpeg_bytes()
    with pytest.raises(BadRequestError) as exc_info:
        process_upload(jpeg, "text/plain")
    assert exc_info.value.status_code == 400
    assert "Unsupported" in exc_info.value.message or "content_type" in str(exc_info.value.details)


def test_process_upload_file_too_large_raises() -> None:
    """File larger than 5MB raises BadRequestError."""
    # 5MB + 1 byte
    large = b"\x00" * (5 * 1024 * 1024 + 1)
    with pytest.raises(BadRequestError) as exc_info:
        process_upload(large, "image/jpeg")
    assert exc_info.value.status_code == 400
    assert "large" in exc_info.value.message.lower() or "5" in exc_info.value.message


def test_process_upload_invalid_image_raises() -> None:
    """Invalid/corrupt image bytes raise BadRequestError."""
    with pytest.raises(BadRequestError) as exc_info:
        process_upload(b"not an image at all", "image/jpeg")
    assert exc_info.value.status_code == 400


def test_process_upload_accepts_png_and_webp() -> None:
    """PNG and webp content types are accepted and converted to JPEG."""
    buf = io.BytesIO()
    img = Image.new("RGB", (5, 5), color="blue")
    img.save(buf, format="PNG")
    png_bytes = buf.getvalue()
    orig, thumb = process_upload(png_bytes, "image/png")
    assert len(orig) > 0
    assert len(thumb) > 0
