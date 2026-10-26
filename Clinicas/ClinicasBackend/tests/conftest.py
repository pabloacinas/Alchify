import os
from pathlib import Path
from urllib.parse import urlsplit
import pytest

# This suite never reads production .env and never calls paid providers.
url = os.environ.get("TEST_DATABASE_URL", "")
if url:
    parsed = urlsplit(url.replace("postgresql+psycopg:", "postgresql:"))
    if parsed.hostname not in ("localhost", "127.0.0.1", "postgres-test") or not any(
        v in parsed.path for v in ("test", "pytest")
    ):
        raise RuntimeError("Tests require a disposable local PostgreSQL test database")
os.environ["DATABASE_URL"] = url
os.environ["CLINIC_ID"] = "clinica-demo"
os.environ["CLINIC_ASSETS_DIR"] = str(
    Path(__file__).resolve().parents[1] / "examples/assets"
)
os.environ["INITIAL_APP_USERNAME"] = "clinic-test"
os.environ["INITIAL_APP_PASSWORD"] = "clinic-test-password"
os.environ["GCP_PROJECT_ID"] = "test-project"
os.environ["APP_ENV"] = "development"
os.environ["MESSAGE_CHANNEL"] = "none"
os.environ["TWILIO_VALIDATE_SIGNATURES"] = "false"
os.environ["SALUDO_GRABACION"] = "true"
os.environ["APP_JWT_SECRET"] = "test-clinics-independent-secret-32-bytes"


@pytest.fixture
def db():
    if not url:
        pytest.skip("TEST_DATABASE_URL required")
    from alembic.config import Config as AlembicConfig
    from alembic import command

    root = Path(__file__).resolve().parents[1]
    config = AlembicConfig(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    command.upgrade(config, "head")
    from alchify_clinics.database.engine import get_db_session
    from alchify_clinics.database.models import Base
    from sqlalchemy import text

    with get_db_session() as session:
        session.execute(
            text(
                "TRUNCATE "
                + ",".join('"' + t.name + '"' for t in Base.metadata.sorted_tables)
                + " RESTART IDENTITY CASCADE"
            )
        )
    from scripts.bootstrap_clinic import bootstrap

    bootstrap()
    return get_db_session
