"""Primitivas criptográficas para credenciales y sesiones."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from alchify.config import Config


_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    return _password_hash.verify(password, encoded)


def create_access_token(*, user_id: int, username: str, restaurant_id: str | None = None) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=Config.AUTH_ACCESS_MINUTES)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "username": username,
            "restaurant_id": restaurant_id or Config.RESTAURANT_ID,
            "type": "access",
            "iat": now,
            "exp": expires,
            "jti": secrets.token_hex(16),
        },
        Config.APP_JWT_SECRET,
        algorithm=Config.APP_JWT_ALGORITHM,
    )
    return token, Config.AUTH_ACCESS_MINUTES * 60


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(
        token,
        Config.APP_JWT_SECRET,
        algorithms=[Config.APP_JWT_ALGORITHM],
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Tipo de token no válido")
    return payload


def create_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
