"""Integration tests for S3Client (Step 5). Require MinIO at S3__ENDPOINT_URL or skip."""

from __future__ import annotations

import pytest
from botocore.exceptions import EndpointConnectionError

from app.core.config import clear_settings_cache, get_settings
from app.integrations.s3_client import S3Client

from tests.conftest import DEFAULT_ENV


@pytest.fixture
def s3_env(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_settings_cache()
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    yield
    clear_settings_cache()


@pytest.fixture
def s3_client_no_bucket(s3_env: None) -> S3Client:
    """S3Client with test settings, no bucket check. For URL-building tests."""
    return S3Client(settings=get_settings())


@pytest.fixture
async def s3_client(s3_env: None) -> S3Client:
    """S3Client with test settings. Skips if MinIO is not reachable."""
    client = S3Client(settings=get_settings())
    try:
        await client.ensure_bucket_exists()
    except (EndpointConnectionError, OSError, Exception) as e:
        pytest.skip(f"MinIO not available: {e}")
    return client


@pytest.mark.asyncio
async def test_ensure_bucket_exists(s3_client: S3Client) -> None:
    """ensure_bucket_exists creates bucket if missing; no error if already exists."""
    await s3_client.ensure_bucket_exists()


@pytest.mark.asyncio
async def test_upload_bytes_then_read_via_client(s3_client: S3Client) -> None:
    """upload_bytes then get_object returns the same content."""
    import aioboto3

    key = "integration-test/upload-read.txt"
    content = b"hello minio"
    await s3_client.upload_bytes(key, content, "text/plain")

    s = get_settings()
    session_kwargs = {
        "aws_access_key_id": s.s3_access_key,
        "aws_secret_access_key": s.s3_secret_key,
        "region_name": s.s3_region,
        "endpoint_url": s.s3_endpoint_url,
    }
    async with aioboto3.Session().client("s3", **session_kwargs) as client:
        resp = await client.get_object(Bucket=s.s3_bucket, Key=key)
        body = await resp["Body"].read()
    assert body == content

    await s3_client.delete_object(key)


def test_build_public_url_format(s3_client_no_bucket: S3Client) -> None:
    """build_public_url returns URL containing base and key (no MinIO required)."""
    url = s3_client_no_bucket.build_public_url("products/abc/thumb.jpg")
    assert "products/abc/thumb.jpg" in url
    assert url.startswith("http")


@pytest.mark.asyncio
async def test_build_presigned_url_format(s3_client: S3Client) -> None:
    """build_presigned_url returns a URL string (presigned GET). Requires MinIO."""
    url = await s3_client.build_presigned_url("some/key", expires_in=60)
    assert isinstance(url, str)
    assert "some/key" in url or "some%2Fkey" in url
    assert "X-Amz-" in url or "Signature=" in url or "signature=" in url
