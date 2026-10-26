"""Ejecuta un lote de reconciliación de costes de llamadas.

Pensado para Cloud Scheduler/Cloud Run Job o ejecución manual con las mismas
variables de entorno del backend. No imprime credenciales ni payloads de
Twilio; solo un resumen JSON del lote.
"""

from __future__ import annotations

import argparse
import json

from alchify_clinics.economics.reconcile import reconcile_due, requeue_twilio_not_found


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument(
        "--requeue-twilio-not-found",
        action="store_true",
        help="Reabre llamadas con 404 terminal después de corregir región/cuenta Twilio.",
    )
    args = parser.parse_args()
    result = {}
    if args.requeue_twilio_not_found:
        result["requeued_twilio_not_found"] = requeue_twilio_not_found()
    result.update(reconcile_due(limit=max(1, min(args.limit, 200))))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
