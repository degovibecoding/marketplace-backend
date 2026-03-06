"""MinIO/S3-compatible client for uploads and URL building."""
from __future__ import annotations

import logging
from typing import Any

import aioboto3
from botocore.exceptions import ClientError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


def _session_kwargs(settings: Settings | None = None) -> dict[str, Any]:
    s = settings or get_settings()
    return {
        "aws_access_key_id": s.s3_access_key,
        "aws_secret_access_key": s.s3_secret_key,
        "region_name": s.s3_region,
        "endpoint_url": s.s3_endpoint_url,
    }


async def ensure_bucket_exists(settings: Settings | None = None) -> None:
    """Create the configured bucket if it does not exist."""
    s = settings or get_settings()
    async with aioboto3.Session().client("s3", **_session_kwargs(s)) as client:
        try:
            await client.head_bucket(Bucket=s.s3_bucket)
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                await client.create_bucket(Bucket=s.s3_bucket)
                logger.info("Created bucket %s", s.s3_bucket)
            else:
                raise


async def upload_bytes(
    key: str,
    content: bytes,
    content_type: str,
    settings: Settings | None = None,
) -> None:
    """Upload bytes to the configured bucket under the given key."""
    s = settings or get_settings()
    async with aioboto3.Session().client("s3", **_session_kwargs(s)) as client:
        await client.put_object(
            Bucket=s.s3_bucket,
            Key=key,
            Body=content,
            ContentType=content_type,
        )


def build_public_url(key: str, settings: Settings | None = None) -> str:
    """Build public URL for an object key (public bucket mode)."""
    s = settings or get_settings()
    base = s.s3_public_base_url.rstrip("/")
    return f"{base}/{key}"


async def delete_object(key: str, settings: Settings | None = None) -> None:
    """Delete object by key. Best-effort; log and ignore if it fails."""
    s = settings or get_settings()
    try:
        async with aioboto3.Session().client("s3", **_session_kwargs(s)) as client:
            await client.delete_object(Bucket=s.s3_bucket, Key=key)
    except Exception as e:
        logger.warning("Failed to delete object %s: %s", key, e)
