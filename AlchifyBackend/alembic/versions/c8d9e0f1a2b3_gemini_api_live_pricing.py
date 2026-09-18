"""Add Gemini Developer API Live pricing.

Revision ID: c8d9e0f1a2b3
Revises: 6b7c8d9e0f1a
"""

from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8d9e0f1a2b3"
down_revision: Union[str, None] = "6b7c8d9e0f1a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_MODEL = "gemini-3.8-live"
_SERVICE = "gemini-api-live"
_SOURCE_URL = "https://ai.google.dev/gemini-api/docs/pricing"
_SOURCE_HASH = "gemini-api-live-2026-09-18"


def upgrade() -> None:
    pricing = sa.table(
        "pricing_catalog",
        sa.column("provider", sa.String), sa.column("service", sa.String),
        sa.column("model", sa.String), sa.column("region", sa.String),
        sa.column("metric", sa.String), sa.column("unit", sa.String),
        sa.column("unit_rate", sa.Numeric), sa.column("currency", sa.String),
        sa.column("effective_from", sa.DateTime(timezone=True)), sa.column("source_url", sa.Text),
        sa.column("source_hash", sa.String),
    )
    effective_from = datetime(2026, 9, 18, tzinfo=timezone.utc)
    op.bulk_insert(
        pricing,
        [
            {"provider": "google", "service": _SERVICE, "model": _MODEL, "region": None, "metric": "input_text_tokens", "unit": "1M_token", "unit_rate": "0.75", "currency": "USD", "effective_from": effective_from, "source_url": _SOURCE_URL, "source_hash": _SOURCE_HASH},
            {"provider": "google", "service": _SERVICE, "model": _MODEL, "region": None, "metric": "input_audio_tokens", "unit": "1M_token", "unit_rate": "3.00", "currency": "USD", "effective_from": effective_from, "source_url": _SOURCE_URL, "source_hash": _SOURCE_HASH},
            {"provider": "google", "service": _SERVICE, "model": _MODEL, "region": None, "metric": "output_text_tokens", "unit": "1M_token", "unit_rate": "4.50", "currency": "USD", "effective_from": effective_from, "source_url": _SOURCE_URL, "source_hash": _SOURCE_HASH},
            {"provider": "google", "service": _SERVICE, "model": _MODEL, "region": None, "metric": "output_audio_tokens", "unit": "1M_token", "unit_rate": "12.00", "currency": "USD", "effective_from": effective_from, "source_url": _SOURCE_URL, "source_hash": _SOURCE_HASH},
        ],
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM pricing_catalog "
            "WHERE provider = :provider AND service = :service AND model = :model "
            "AND source_hash = :source_hash"
        ).bindparams(
            provider="google",
            service=_SERVICE,
            model=_MODEL,
            source_hash=_SOURCE_HASH,
        )
    )
