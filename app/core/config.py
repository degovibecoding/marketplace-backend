from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _parse_cors_origins(value: Any) -> Any:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        raw_value = value.strip()
        if not raw_value:
            return []
        if raw_value.startswith("["):
            return json.loads(raw_value)
        return [item.strip() for item in raw_value.split(",") if item.strip()]
    return value


class AppSettings(BaseModel):
    env: Literal["local", "dev", "test", "prod"]
    cors_origins: list[str]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> Any:
        return _parse_cors_origins(value)


class DatabaseSettings(BaseModel):
    url: str


class AuthSettings(BaseModel):
    jwt_secret: str
    jwt_ttl_minutes: int = Field(gt=0)


class AdminSettings(BaseModel):
    username: str
    password_hash: str


class S3Settings(BaseModel):
    endpoint_url: str
    region: str
    access_key: str
    secret_key: str
    bucket: str
    public_base_url: str
    url_mode: Literal["public", "presigned"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    app: AppSettings
    database: DatabaseSettings
    auth: AuthSettings
    admin: AdminSettings
    s3: S3Settings

    @property
    def app_env(self) -> str:
        return self.app.env

    @property
    def database_url(self) -> str:
        return self.database.url

    @property
    def cors_origins(self) -> list[str]:
        return self.app.cors_origins

    @property
    def jwt_secret(self) -> str:
        return self.auth.jwt_secret

    @property
    def jwt_ttl_minutes(self) -> int:
        return self.auth.jwt_ttl_minutes

    @property
    def admin_username(self) -> str:
        return self.admin.username

    @property
    def admin_password_hash(self) -> str:
        return self.admin.password_hash

    @property
    def s3_endpoint_url(self) -> str:
        return self.s3.endpoint_url

    @property
    def s3_region(self) -> str:
        return self.s3.region

    @property
    def s3_access_key(self) -> str:
        return self.s3.access_key

    @property
    def s3_secret_key(self) -> str:
        return self.s3.secret_key

    @property
    def s3_bucket(self) -> str:
        return self.s3.bucket

    @property
    def s3_public_base_url(self) -> str:
        return self.s3.public_base_url

    @property
    def s3_url_mode(self) -> str:
        return self.s3.url_mode


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
