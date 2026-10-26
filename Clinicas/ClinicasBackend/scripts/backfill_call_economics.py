"""Crea resúmenes para llamadas históricas sin inventar uso de Vertex.

Solo usa duración/fechas de ``llamadas``. Los tokens antiguos quedan ausentes
y el estado permanece ``partial`` hasta que una fuente verificable los aporte.
Después intenta reconciliar precios reales de Twilio.
"""

from __future__ import annotations

import argparse
from decimal import Decimal
from datetime import datetime, timezone

from sqlalchemy import select

from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import CallEconomics, Llamada
from alchify_clinics.economics.reconcile import reconcile_due
from alchify_clinics.economics.service import EconomicsService


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=500)
    parser.add_argument("--since", type=datetime.fromisoformat)
    args = parser.parse_args()
    limit = max(1, min(args.limit, 5000))
    created = 0
    with get_db_session() as session:
        query = (
            select(Llamada)
            .outerjoin(
                CallEconomics,
                (CallEconomics.call_id == Llamada.id)
                & (CallEconomics.clinic_id == Llamada.clinic_id),
            )
            .where(
                Llamada.clinic_id == Config.CLINIC_ID,
                Llamada.finalizada_en.is_not(None),
                CallEconomics.call_id.is_(None),
            )
            .order_by(Llamada.id.asc())
            .limit(limit)
        )
        if args.since is not None:
            query = query.where(Llamada.finalizada_en >= args.since)
        llamadas = session.execute(query).scalars().all()
    service = EconomicsService()
    for llamada in llamadas:
        ended = llamada.finalizada_en or datetime.now(timezone.utc)
        started = llamada.iniciada_en or ended
        service.persist_final(
            call_id=llamada.id,
            clinic_id=llamada.clinic_id,
            local_duration_seconds=max(
                Decimal("0"), Decimal(str((ended - started).total_seconds()))
            ),
            finalizada_en=ended,
            runtime_snapshot={"backfill": True, "source": "llamadas"},
            recorder=None,
        )
        created += 1
    result = reconcile_due(limit=limit)
    print({"summaries_created": created, "reconciliation": result})


if __name__ == "__main__":
    main()
