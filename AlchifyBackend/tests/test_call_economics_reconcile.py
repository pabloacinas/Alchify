from __future__ import annotations

from contextlib import nullcontext
from datetime import date
from decimal import Decimal

from alchify.economics import reconcile


class _Response:
    def __init__(self, payload: str):
        self.payload = payload.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class _Session:
    def execute(self, *_args, **_kwargs):
        return None


def test_ecb_usd_reference_is_inverted_for_usd_to_eur(monkeypatch):
    csv = (
        "CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE\n"
        "USD,EUR,2026-09-16,1.1537\n"
    )
    monkeypatch.setattr(reconcile.urllib.request, "urlopen", lambda *_args, **_kwargs: _Response(csv))
    monkeypatch.setattr(reconcile, "get_db_session", lambda: nullcontext(_Session()))

    rate = reconcile.refresh_fx_rate(date(2026, 9, 16))

    assert rate is not None
    assert abs(rate - (Decimal("1") / Decimal("1.1537"))) < Decimal("0.000000000001")
