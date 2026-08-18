"""Dependencias HTTP.

La identidad se deja como interfaz para el Hito E. En V1 no autentica ni
autoriza: sólo aporta el contexto monorestaurante que usarán futuras capas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet

from alchify.reservations.management_service import ManagementService


@dataclass(frozen=True)
class UserContext:
    """Contexto de autorización futuro, deliberadamente sin autenticación V1."""

    restaurant_id: str = "default"
    subject: str | None = None
    roles: FrozenSet[str] = frozenset()


def get_user_context() -> UserContext:
    """Devuelve el contexto anónimo actual hasta implementar autenticación real."""

    return UserContext()


def get_management_service() -> ManagementService:
    """Crea el adaptador de casos de uso para una petición HTTP."""

    return ManagementService()
