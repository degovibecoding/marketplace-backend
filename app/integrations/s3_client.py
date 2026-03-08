"""MinIO/S3-compatible client: upload, delete, build public/presigned URL, ensure bucket."""

from __future__ import annotations

import json
import logging
from typing import Any

import aioboto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import Settings, get_settings

# Best-effort operations (e.g. delete after DB commit) use short timeout and no retries
# so the API responds quickly when S3/MinIO is unavailable.
_S3_BEST_EFFORT_CONFIG = Config(
    connect_timeout=5,
    read_timeout=5,
    retries={"mode": "standard", "total_max_attempts": 1},
)

logger = logging.getLogger(__name__)


def _session_kwargs(settings: Settings) -> dict[str, Any]:
    return {
        "aws_access_key_id": settings.s3_access_key,
        "aws_secret_access_key": settings.s3_secret_key,
        "region_name": settings.s3_region,
        "endpoint_url": settings.s3_endpoint_url,
    }


class S3Client:
    """
    S3/MinIO client: ensure bucket, upload_bytes, delete_object, build_public_url, build_presigned_url.
    Injected with settings; caller manages lifecycle.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    async def ensure_bucket_exists(self) -> None:
        """Create the configured bucket if it does not exist. In public mode, set GetObject policy."""
        s = self._settings
        async with aioboto3.Session().client("s3", **_session_kwargs(s)) as client:
            try:
                await client.head_bucket(Bucket=s.s3_bucket)
            except ClientError as e:
                code = e.response.get("Error", {}).get("Code", "")
                if code == "404" or code == "NoSuchBucket":
                    await client.create_bucket(Bucket=s.s3_bucket)
                    logger.info("Created bucket %s", s.s3_bucket)
                else:
                    raise
            if s.s3_url_mode == "public":
                policy = {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Sid": "PublicReadGetObject",
                            "Effect": "Allow",
                            "Principal": "*",
                            "Action": "s3:GetObject",
                            "Resource": f"arn:aws:s3:::{s.s3_bucket}/*",
                        }
                    ],
                }
                try:
                    await client.put_bucket_policy(
                        Bucket=s.s3_bucket,
                        Policy=json.dumps(policy),
                    )
                    logger.debug("Set public GetObject policy on bucket %s", s.s3_bucket)
                except ClientError as pe:
                    logger.warning(
                        "Could not set bucket policy on %s: %s",
                        s.s3_bucket,
                        pe,
                    )

    async def upload_bytes(self, key: str, content: bytes, content_type: str) -> None:
        """Upload bytes to the configured bucket under the given key."""
        s = self._settings
        async with aioboto3.Session().client("s3", **_session_kwargs(s)) as client:
            await client.put_object(
                Bucket=s.s3_bucket,
                Key=key,
                Body=content,
                ContentType=content_type,
            )

    async def delete_object(self, key: str) -> None:
        """Delete object by key. Best-effort; log and ignore if it fails. Uses short timeout."""
        s = self._settings
        try:
            async with aioboto3.Session().client(
                "s3", config=_S3_BEST_EFFORT_CONFIG, **_session_kwargs(s)
            ) as client:
                await client.delete_object(Bucket=s.s3_bucket, Key=key)
        except Exception as e:
            logger.warning("Failed to delete object %s: %s", key, e)

    def build_public_url(self, key: str) -> str:
        """Build public URL for an object key (public bucket mode)."""
        base = self._settings.s3_public_base_url.rstrip("/")
        return f"{base}/{key}"

    async def build_presigned_url(self, key: str, expires_in: int = 3600) -> str:
        """Generate presigned GET URL for the object. expires_in in seconds."""
        s = self._settings
        async with aioboto3.Session().client("s3", **_session_kwargs(s)) as client:
            # In aioboto3 all client methods are async and must be awaited
            url = await client.generate_presigned_url(
                "get_object",
                Params={"Bucket": s.s3_bucket, "Key": key},
                ExpiresIn=expires_in,
            )
            return url

    async def upload_two_with_rollback(
        self,
        key1: str,
        content1: bytes,
        content_type1: str,
        key2: str,
        content2: bytes,
        content_type2: str,
    ) -> None:
        """
        Upload two objects; if the second fails, delete the first and re-raise.
        Use before committing DB so that partial state is not persisted.
        """
        await self.upload_bytes(key1, content1, content_type1)
        try:
            await self.upload_bytes(key2, content2, content_type2)
        except Exception:
            await self.delete_object(key1)
            raise


# Module-level helpers for backward compatibility (e.g. seed script).


async def ensure_bucket_exists(settings: Settings | None = None) -> None:
    """Create the configured bucket if it does not exist."""
    client = S3Client(settings=settings or get_settings())
    await client.ensure_bucket_exists()


async def upload_bytes(
    key: str,
    content: bytes,
    content_type: str,
    settings: Settings | None = None,
) -> None:
    """Upload bytes to the configured bucket under the given key."""
    client = S3Client(settings=settings or get_settings())
    await client.upload_bytes(key, content, content_type)


def build_public_url(key: str, settings: Settings | None = None) -> str:
    """Build public URL for an object key (public bucket mode)."""
    client = S3Client(settings=settings or get_settings())
    return client.build_public_url(key)


async def delete_object(key: str, settings: Settings | None = None) -> None:
    """Delete object by key. Best-effort; log and ignore if it fails."""
    client = S3Client(settings=settings or get_settings())
    await client.delete_object(key)


async def build_presigned_url(
    key: str,
    expires_in: int = 3600,
    settings: Settings | None = None,
) -> str:
    """Generate presigned GET URL for the object."""
    client = S3Client(settings=settings or get_settings())
    return await client.build_presigned_url(key, expires_in=expires_in)
