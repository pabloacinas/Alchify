import json, sys
from pathlib import Path
from datetime import datetime
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alchify_clinics.database.models import PricingCatalog
from alchify_clinics.database.engine import get_db_session


def apply_pricing(data, session=None):
    if session is None:
        with get_db_session() as own:
            apply_pricing(data, own)
        return
    for value in data["rates"]:
        r = {**value, "effective_from": datetime.fromisoformat(value["effective_from"])}
        query = select(PricingCatalog).where(
            *(
                getattr(PricingCatalog, k) == r[k]
                for k in (
                    "provider",
                    "service",
                    "model",
                    "region",
                    "metric",
                    "effective_from",
                )
            )
        )
        if session.scalar(query) is None:
            session.add(PricingCatalog(**r))


if __name__ == "__main__":
    apply_pricing(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
