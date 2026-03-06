"""Image processing: validate uploads, normalize to JPEG, generate thumbnail."""

from __future__ import annotations

import io

from PIL import Image

from app.core.exceptions import BadRequestError

ALLOWED_CONTENT_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
THUMBNAIL_SIZE = (400, 400)


def process_upload(content: bytes, content_type: str) -> tuple[bytes, bytes]:
    """
    Validate image, normalize to JPEG, generate thumbnail.
    Returns (original_jpeg_bytes, thumbnail_jpeg_bytes).
    Raises BadRequestError if content_type not allowed, size > 5MB, or image invalid.
    """
    if content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise BadRequestError(
            f"Unsupported image type: {content_type}. Allowed: jpeg, png, webp.",
            details={"content_type": content_type},
        )
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise BadRequestError(
            f"File too large. Maximum size is {MAX_FILE_SIZE_BYTES // (1024*1024)} MB.",
            details={"max_bytes": MAX_FILE_SIZE_BYTES},
        )
    try:
        img = Image.open(io.BytesIO(content))
    except Exception as e:
        raise BadRequestError(
            "Invalid or corrupted image file.",
            details={"reason": str(e)},
        ) from e
    img = img.convert("RGB")
    out_orig = io.BytesIO()
    img.save(out_orig, format="JPEG", quality=90)
    original_bytes = out_orig.getvalue()

    img.thumbnail(THUMBNAIL_SIZE, resample=Image.Resampling.LANCZOS)
    out_thumb = io.BytesIO()
    img.save(out_thumb, format="JPEG", quality=85)
    thumbnail_bytes = out_thumb.getvalue()

    return (original_bytes, thumbnail_bytes)
