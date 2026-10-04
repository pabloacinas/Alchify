"""Preview/apply the duration from the original Cloud Run environment, without schema changes."""

import argparse
import json
import os
import sys
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alchify.database.engine import get_db_session
from alchify.restaurant.duration_transition import transfer_duration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--operator", required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--batch-id", default=str(uuid4()))
    args = parser.parse_args()
    minutes = os.getenv("RESERVATION_DURATION_MINUTES", "").strip()
    hours = os.getenv("RESERVATION_DURATION_HOURS", "").strip()
    if not minutes and not hours:
        raise SystemExit("No existe una duración de origen; no se modifica PostgreSQL.")
    value = Decimal(minutes) if minutes else Decimal(hours) * 60
    if not value.is_finite() or value != value.to_integral_value():
        raise SystemExit("La duración de origen no equivale a minutos enteros.")
    with get_db_session() as session:
        result = transfer_duration(session, minutes=int(value), batch_id=args.batch_id,
                                   operator=args.operator, source_revision=args.source_revision, apply=args.apply)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
