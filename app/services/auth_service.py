"""Auth service: admin login and JWT verification."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.bcrypt import BcryptHasher

from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError

JWT_ALGORITHM = "HS256"
JWT_TYPE_ACCESS = "access"
JWT_SUB_ADMIN = "admin"


@dataclass(frozen=True)
class AdminPrincipal:
    """Authenticated admin identity from JWT."""

    sub: str
    type: str


def _get_password_hash(settings: Settings) -> PasswordHash:
    """Password hash verifier (bcrypt, compatible with common admin hash storage)."""
    return PasswordHash((BcryptHasher(),))


def _verify_password(plain: str, hashed: str, settings: Settings) -> bool:
    ph = _get_password_hash(settings)
    return ph.verify(plain, hashed)


def _create_access_token(settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.jwt_ttl_minutes)
    payload = {
        "sub": JWT_SUB_ADMIN,
        "type": JWT_TYPE_ACCESS,
        "exp": exp,
        "iat": now,
    }
    return jwt.encode(
        payload,
        settings.jwt_secret,
        algorithm=JWT_ALGORITHM,
    )


class AuthService:
    """Admin login and token verification. Depends on settings."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def login(self, username: str, password: str) -> str:
        """
        Verify admin credentials and return JWT access token.
        Raises UnauthorizedError if username or password is wrong.
        """
        s = self._settings
        if username != s.admin_username:
            raise UnauthorizedError("Invalid credentials")
        if not _verify_password(password, s.admin_password_hash, s):
            raise UnauthorizedError("Invalid credentials")
        return _create_access_token(s)

    def verify_access_token(self, token: str) -> AdminPrincipal:
        """
        Decode and validate JWT; return AdminPrincipal.
        Raises UnauthorizedError if token is invalid or expired.
        """
        try:
            payload = jwt.decode(
                token,
                self._settings.jwt_secret,
                algorithms=[JWT_ALGORITHM],
            )
        except jwt.InvalidTokenError:
            raise UnauthorizedError("Invalid or expired token")
        if payload.get("type") != JWT_TYPE_ACCESS:
            raise UnauthorizedError("Invalid token type")
        sub = payload.get("sub")
        if not sub:
            raise UnauthorizedError("Invalid token")
        return AdminPrincipal(sub=sub, type=payload["type"])
