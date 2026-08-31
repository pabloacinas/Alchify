"""Dependencias HTTP.

La identidad se deja como interfaz para el Hito E. En V1 no autentica ni
autoriza: sólo aporta el contexto monorestaurante que usarán futuras capas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from alchify.auth.security import decode_access_token
from alchify.config import Config
from alchify.auth.service import AuthenticationError
from alchify.database.engine import get_db_session
from alchify.database.models import AppUser

from alchify.reservations.management_service import ManagementService


@dataclass(frozen=True)
class UserContext:
    """Contexto de autorización futuro, deliberadamente sin autenticación V1."""

    restaurant_id: str = "default"
    subject: str | None = None
    username: str | None = None
    roles: FrozenSet[str] = frozenset()


_bearer = HTTPBearer(auto_error=False)


def get_user_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> UserContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("no_autenticado", "Debes iniciar sesión.")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
        if payload.get("restaurant_id") != Config.RESTAURANT_ID:
            raise jwt.InvalidTokenError("Restaurante del token no válido")
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as error:
        raise AuthenticationError("sesion_invalida", "La sesión ha caducado.") from error
    with get_db_session() as session:
        user = session.get(AppUser, user_id)
        if user is None or not user.active:
            raise AuthenticationError("sesion_invalida", "La sesión ha caducado.")
        return UserContext(restaurant_id=Config.RESTAURANT_ID, subject=str(user.id), username=user.username, roles=frozenset({"restaurant"}))


def get_management_service() -> ManagementService:
    """Crea el adaptador de casos de uso para una petición HTTP."""

    return ManagementService()


def require_complete_mode() -> None:
    if Config.ALCHIFY_MODE != "complete":
        from alchify.reservations.domain import ReservationDomainError
        raise ReservationDomainError(
            "funcionalidad_no_disponible",
            "Esta funcionalidad no está disponible en el modo contratado.",
        )


def require_basic_mode() -> None:
    if Config.ALCHIFY_MODE != "basic":
        from alchify.reservations.domain import ReservationDomainError
        raise ReservationDomainError(
            "funcionalidad_no_disponible",
            "La bandeja de solicitudes solo está disponible en modo basic.",
        )
