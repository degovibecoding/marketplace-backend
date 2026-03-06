from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings, clear_settings_cache


def test_settings_load_from_env(settings_env: dict[str, str]) -> None:
    settings = Settings()

    assert settings.app_env == "test"
    assert settings.database_url == settings_env["DATABASE__URL"]
    assert settings.cors_origins == [
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]
    assert settings.jwt_secret == settings_env["AUTH__JWT_SECRET"]
    assert settings.jwt_ttl_minutes == 60
    assert settings.admin_username == settings_env["ADMIN__USERNAME"]
    assert settings.admin_password_hash == settings_env["ADMIN__PASSWORD_HASH"]
    assert settings.s3_endpoint_url == settings_env["S3__ENDPOINT_URL"]
    assert settings.s3_region == settings_env["S3__REGION"]
    assert settings.s3_access_key == settings_env["S3__ACCESS_KEY"]
    assert settings.s3_secret_key == settings_env["S3__SECRET_KEY"]
    assert settings.s3_bucket == settings_env["S3__BUCKET"]
    assert settings.s3_public_base_url == settings_env["S3__PUBLIC_BASE_URL"]
    assert settings.s3_url_mode == settings_env["S3__URL_MODE"]


def test_application_creation_fails_without_required_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for env_name in (
        "APP__ENV",
        "APP__CORS_ORIGINS",
        "DATABASE__URL",
        "AUTH__JWT_SECRET",
        "AUTH__JWT_TTL_MINUTES",
        "ADMIN__USERNAME",
        "ADMIN__PASSWORD_HASH",
        "S3__ENDPOINT_URL",
        "S3__REGION",
        "S3__ACCESS_KEY",
        "S3__SECRET_KEY",
        "S3__BUCKET",
        "S3__PUBLIC_BASE_URL",
        "S3__URL_MODE",
    ):
        monkeypatch.delenv(env_name, raising=False)

    clear_settings_cache()

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    error_message = str(exc_info.value)
    assert "Field required" in error_message
    assert "app" in error_message
