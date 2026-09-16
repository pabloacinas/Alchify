"""Ejecuta un lote de reconciliación de costes de llamadas.

Pensado para Cloud Scheduler/Cloud Run Job o ejecución manual con las mismas
variables de entorno del backend. No imprime credenciales ni payloads de
Twilio; solo un resumen JSON del lote.
"""

from __future__ import annotations

import argparse
import json

from alchify.economics.reconcile import reconcile_due


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    print(json.dumps(reconcile_due(limit=max(1, min(args.limit, 200))), sort_keys=True))


if __name__ == "__main__":
    main()
