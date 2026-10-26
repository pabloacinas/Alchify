"""Imprime un informe compacto y seguro del ledger económico.

Pensado para validaciones operativas y reconciliaciones: no expone credenciales
ni el JSON bruto del proveedor, solo los campos contables consultables.
"""

from __future__ import annotations

import argparse
import json

from sqlalchemy import text

from alchify_clinics.database.engine import get_db_session


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    limit = max(1, min(args.limit, 100))
    query = text(
        """
        SELECT call_sid, clinic_id, iniciada_en, finalizada_en,
               local_duration_seconds, twilio_duration_seconds,
               voice_direct_cost,
               COALESCE((SELECT SUM(reporting_amount) FROM call_cost_components c
                         WHERE c.call_id = s.call_id AND c.provider = 'google'
                           AND c.service IN ('vertex-ai-live', 'gemini-api-live')), 0) AS gemini_live_cost,
               COALESCE((SELECT SUM(reporting_amount) FROM call_cost_components c
                         WHERE c.call_id = s.call_id AND c.service = 'cloud-run'), 0) AS cloud_run_cost,
               linked_messaging_cost, direct_cost,
               allocated_cost, total_call_cost, interaction_total_cost,
               reconciled_total_call_cost, reconciled_cost_per_minute,
               cost_per_minute, economics_status, calculated_at, reconciled_at,
               next_attempt_at, reconciliation_attempts, last_error
        FROM call_cost_summary s
        ORDER BY finalizada_en DESC NULLS LAST
        LIMIT :limit
        """
    )
    with get_db_session() as session:
        rows = [
            dict(row) for row in session.execute(query, {"limit": limit}).mappings()
        ]
    print(json.dumps(rows, default=str, ensure_ascii=False))


if __name__ == "__main__":
    main()
