"""Coordinación durable de escrituras remotas sin reintentos implícitos."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import ExternalReservationReference, ReservationProviderOperation


@dataclass(frozen=True, slots=True)
class OperationClaim:
    execute: bool
    status: str
    result: dict[str, Any] | None = None


def command_hash(command: dict[str, Any]) -> str:
    raw = json.dumps(command, sort_keys=True, default=str, ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()


class ProviderOperationStore:
    """Usa una clave única por tenant para que una confirmación se envíe una vez."""

    def claim(self, provider: str, operation_key: str, operation_type: str, command: dict[str, Any]) -> OperationClaim:
        digest = command_hash(command)
        with get_db_session() as session:
            created = session.execute(
                insert(ReservationProviderOperation)
                .values(
                    restaurant_id=Config.RESTAURANT_ID,
                    provider=provider,
                    operation_key=operation_key,
                    operation_type=operation_type,
                    command_hash=digest,
                    status="pending",
                )
                .on_conflict_do_nothing(
                    index_elements=["restaurant_id", "provider", "operation_key"]
                )
                .returning(ReservationProviderOperation.id)
            ).scalar_one_or_none()
            if created is not None:
                return OperationClaim(True, "pending")
            existing = session.execute(select(ReservationProviderOperation).where(
                ReservationProviderOperation.restaurant_id == Config.RESTAURANT_ID,
                ReservationProviderOperation.provider == provider,
                ReservationProviderOperation.operation_key == operation_key,
            )).scalar_one()
            if existing.command_hash != digest:
                return OperationClaim(False, "conflict")
            return OperationClaim(False, existing.status, dict(existing.result or {}) or None)

    def finish(
        self,
        provider: str,
        operation_key: str,
        *,
        status: str,
        result: dict[str, Any] | None = None,
        external_id: str | None = None,
        public_code: str | None = None,
    ) -> None:
        safe_result = dict(result or {})
        with get_db_session() as session:
            if external_id:
                session.execute(
                    insert(ExternalReservationReference)
                    .values(
                        restaurant_id=Config.RESTAURANT_ID,
                        provider=provider,
                        external_id=external_id,
                        public_code=public_code,
                    )
                    .on_conflict_do_update(
                        index_elements=["restaurant_id", "provider", "external_id"],
                        set_={"public_code": public_code},
                    )
                )
            session.execute(
                update(ReservationProviderOperation)
                .where(
                    ReservationProviderOperation.restaurant_id == Config.RESTAURANT_ID,
                    ReservationProviderOperation.provider == provider,
                    ReservationProviderOperation.operation_key == operation_key,
                )
                .values(status=status, result=safe_result or None, external_id=external_id)
            )
