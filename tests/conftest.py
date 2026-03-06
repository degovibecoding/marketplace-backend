from __future__ import annotations

import pytest

from app.core.config import clear_settings_cache

DEFAULT_ENV = {
    "APP__ENV": "test",
    "APP__CORS_ORIGINS": '["http://localhost:3000","http://127.0.0.1:5173"]',
    "DATABASE__URL": "postgresql+asyncpg://postgres:postgres@localhost:5432/marketplace_test",
    "AUTH__JWT_SECRET": "test-secret",
    "AUTH__JWT_TTL_MINUTES": "60",
    "ADMIN__USERNAME": "admin",
    "ADMIN__PASSWORD_HASH": "test-password-hash",
    "S3__ENDPOINT_URL": "http://localhost:9000",
    "S3__REGION": "us-east-1",
    "S3__ACCESS_KEY": "minioadmin",
    "S3__SECRET_KEY": "minioadmin",
    "S3__BUCKET": "marketplace",
    "S3__PUBLIC_BASE_URL": "http://localhost:9000/marketplace",
    "S3__URL_MODE": "public",
}


@pytest.fixture
def settings_env(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    clear_settings_cache()
    for key, value in DEFAULT_ENV.items():
        monkeypatch.setenv(key, value)

    yield DEFAULT_ENV

    clear_settings_cache()
