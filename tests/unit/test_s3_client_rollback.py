"""Unit tests for S3Client upload_two_with_rollback (rollback on second upload failure)."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock

from app.core.config import clear_settings_cache, get_settings
from app.integrations.s3_client import S3Client

from tests.conftest import DEFAULT_ENV


@pytest.fixture
def s3_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_settings_cache()
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)
    yield
    clear_settings_cache()


@pytest.mark.asyncio
async def test_upload_two_with_rollback_deletes_first_on_second_failure(
    s3_settings_env: None,
) -> None:
    """When second upload fails, first object is deleted and exception is re-raised."""
    client = S3Client(settings=get_settings())

    async def fake_upload(key: str, content: bytes, content_type: str) -> None:
        if key == "first":
            return
        raise RuntimeError("second upload failed")

    client.upload_bytes = AsyncMock(side_effect=fake_upload)
    client.delete_object = AsyncMock()

    with pytest.raises(RuntimeError, match="second upload failed"):
        await client.upload_two_with_rollback(
            "first", b"a", "text/plain",
            "second", b"b", "text/plain",
        )

    client.delete_object.assert_called_once_with("first")


@pytest.mark.asyncio
async def test_upload_two_with_rollback_success_no_delete(
    s3_settings_env: None,
) -> None:
    """When both uploads succeed, delete_object is not called."""
    client = S3Client(settings=get_settings())
    client.upload_bytes = AsyncMock()
    client.delete_object = AsyncMock()

    await client.upload_two_with_rollback(
        "k1", b"a", "text/plain",
        "k2", b"b", "text/plain",
    )

    assert client.upload_bytes.await_count == 2
    client.delete_object.assert_not_called()
