"""Reconciliación eventual de precios Twilio y de costes derivados."""

from __future__ import annotations

import logging
import csv
import io
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import CallCostComponent, CallEconomics, FxRate, Llamada, MessageDelivery, NotificationEvent
from .service import EconomicsService, REPORTING_CURRENCY, _fx


logger = logging.getLogger(__name__)
RETRY_DELAYS = (60, 300, 900, 3600, 21600, 86400, 172800)


def refresh_fx_rate(rate_date, *, base: str = "USD", quote: str = REPORTING_CURRENCY) -> Decimal | None:
    """Obtiene el cambio ECB del día y lo guarda; nunca se ejecuta en la voz.

    El API puede no tener datos en fines de semana/festivos. En ese caso se
    conserva la última cotización anterior mediante ``_fx``.
    """

    if base == quote:
        return Decimal("1")
    # Se pide una ventana corta: en fines de semana/festivos o cuando el reloj
    # de la aplicación está por delante del último dato publicado, se usa la
    # observación más reciente no posterior a ``rate_date``.
    start_date = rate_date - timedelta(days=7)
    params = urllib.parse.urlencode({
        "startPeriod": start_date.isoformat(),
        "endPeriod": rate_date.isoformat(),
        "format": "csvdata",
    })
    url = f"https://data-api.ecb.europa.eu/service/data/EXR/D.{base}.{quote}.SP00.A?{params}"
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            rows = list(csv.DictReader(io.StringIO(response.read().decode("utf-8"))))
        candidates = [
            row for row in rows
            if row.get("OBS_VALUE") and row.get("TIME_PERIOD")
            and row.get("TIME_PERIOD") <= rate_date.isoformat()
        ]
        latest = max(candidates, key=lambda row: row.get("TIME_PERIOD", ""), default=None)
        value = latest.get("OBS_VALUE") if latest else None
        quoted_per_eur = _decimal(value)
        if quoted_per_eur is None or quoted_per_eur <= 0:
            return None
        # ECB publica sus referencias como unidades de ``base`` por un EUR
        # (por ejemplo, 1 EUR = 1.1537 USD). El ledger necesita exactamente
        # lo contrario: EUR por una unidad de la moneda de origen.
        if latest.get("CURRENCY") != base or latest.get("CURRENCY_DENOM") != quote:
            logger.warning("fx_rate_unexpected_ecb_pair base=%s quote=%s", base, quote)
            return None
        rate = Decimal("1") / quoted_per_eur
        with get_db_session() as session:
            stmt = insert(FxRate.__table__).values(
                rate_date=rate_date,
                base_currency=base,
                quote_currency=quote,
                rate=rate,
                source="ecb-exr",
                source_reference=url,
            ).on_conflict_do_update(
                constraint="uq_fx_rates_day_pair_source",
                set_={"rate": rate, "source_reference": url},
            )
            session.execute(stmt)
        return rate
    except Exception as error:
        logger.warning("fx_rate_refresh_failed date=%s error=%s", rate_date, type(error).__name__)
        return None


def _decimal(value) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _twilio_client():
    if not Config.TWILIO_ACCOUNT_SID or not Config.TWILIO_AUTH_TOKEN:
        return None
    from twilio.rest import Client
    return Client(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN)


def _twilio_voice_pricing_amount(client, call_resource) -> tuple[Decimal, Decimal, str] | None:
    """Calcula conectividad con Pricing API cuando Call.price no está poblado.

    Twilio documenta Call.price como eventual. En algunas cuentas el recurso
    permanece sin precio incluso mucho después de terminar la llamada, mientras
    Usage Records sí contienen facturación. Para no convertir ese None en coste
    cero usamos la tarifa account-specific del Pricing API y los minutos
    facturados de la llamada.
    """

    duration = _decimal(getattr(call_resource, "duration", None))
    destination = str(getattr(call_resource, "to", None) or "").strip()
    if duration is None or duration <= 0 or not destination:
        return None

    pricing = client.pricing.v2.voice.numbers.get(destination).fetch()
    direction = str(getattr(call_resource, "direction", "") or "").lower()
    rate = None
    if direction == "inbound":
        inbound = getattr(pricing, "inbound_call_price", None) or {}
        rate = _decimal(
            inbound.get("current_price") if isinstance(inbound, dict)
            else getattr(inbound, "current_price", None)
        )
    else:
        outbound = getattr(pricing, "outbound_call_prices", None) or []
        candidates: list[tuple[Decimal, list[str]]] = []
        for item in outbound:
            if isinstance(item, dict):
                current = _decimal(item.get("current_price"))
                prefixes = [str(value) for value in (item.get("origination_prefixes") or [])]
            else:
                current = _decimal(getattr(item, "current_price", None))
                prefixes = [str(value) for value in (getattr(item, "origination_prefixes", None) or [])]
            if current is not None:
                candidates.append((current, prefixes))
        if candidates:
            origin = str(
                getattr(call_resource, "from_", None)
                or getattr(call_resource, "from", None)
                or ""
            ).lstrip("+")
            specific: list[tuple[int, Decimal]] = []
            for value, prefixes in candidates:
                for prefix in prefixes:
                    normalized = prefix.lstrip("+")
                    if normalized != "ALL" and origin.startswith(normalized):
                        specific.append((len(normalized), value))
            if specific:
                rate = max(specific, key=lambda item: item[0])[1]
            else:
                universal = next((value for value, prefixes in candidates if "ALL" in prefixes), None)
                rate = universal if universal is not None else candidates[0][0]

    if rate is None:
        return None
    billed_minutes = (duration / Decimal("60")).to_integral_value(rounding=ROUND_CEILING)
    currency = str(getattr(pricing, "price_unit", None) or "USD").upper()
    return rate * billed_minutes, rate, currency


def _add_twilio_component(
    session,
    *,
    summary,
    sid: str,
    call_resource,
    component_type: str = "voice",
    client=None,
) -> bool:
    raw_price = _decimal(getattr(call_resource, "price", None))
    pricing_rate = None
    calculated_from_pricing = False
    if raw_price is None:
        if component_type != "voice" or client is None:
            return False
        try:
            fallback = _twilio_voice_pricing_amount(client, call_resource)
        except Exception as error:
            logger.warning(
                "twilio_pricing_api_failed call_sid=%s error=%s",
                sid,
                type(error).__name__,
            )
            return False
        if fallback is None:
            return False
        amount, pricing_rate, currency = fallback
        calculated_from_pricing = True
    else:
        currency = str(getattr(call_resource, "price_unit", None) or "USD").upper()
        amount = abs(raw_price)
    observed = getattr(call_resource, "end_time", None) or datetime.now(timezone.utc)
    idem = f"twilio:{component_type}:{sid}"
    if session.execute(select(CallCostComponent.id).where(CallCostComponent.restaurant_id == summary.restaurant_id, CallCostComponent.idempotency_key == idem)).scalar_one_or_none() is not None:
        return True
    fx = _fx(session, observed, currency, REPORTING_CURRENCY)
    session.add(CallCostComponent(
        call_id=summary.call_id,
        restaurant_id=summary.restaurant_id,
        component_type=component_type,
        provider="twilio",
        service="voice" if component_type == "voice" else "messaging",
        source_reference=sid,
        accuracy="usage_calculated" if calculated_from_pricing else "provider_actual",
        quantity=_decimal(getattr(call_resource, "duration", None)),
        quantity_unit="second" if component_type == "voice" else "message",
        unit_rate=pricing_rate,
        native_amount=amount,
        native_currency=currency,
        reporting_amount=(amount * fx if fx is not None else None),
        reporting_currency=REPORTING_CURRENCY,
        cost_basis="gross",
        pricing_version="twilio-pricing-api-current" if calculated_from_pricing else "twilio-resource-price",
        observed_at=observed,
        raw_metadata={
            "sid": sid,
            "price_signed": str(raw_price),
            "price_unit": currency,
            "status": str(getattr(call_resource, "status", "") or ""),
            "duration_seconds": str(getattr(call_resource, "duration", "") or ""),
            "date_updated": str(getattr(call_resource, "date_updated", "") or ""),
            "price_source": "pricing_api" if calculated_from_pricing else "call_resource",
            "pricing_rate_per_minute": str(pricing_rate) if pricing_rate is not None else None,
        },
        idempotency_key=idem,
    ))
    return True


def _hydrate_reporting_amounts(session, summary: CallEconomics) -> bool:
    """Completa EUR para líneas ya guardadas cuando ECB llegó después.

    La voz no espera a una red externa. Por tanto, Vertex/Cloud Run pueden
    haber quedado primero con importe nativo USD y sin EUR; esta fase hace que
    la reconciliación sea convergente en vez de dejar llamadas parciales.
    """

    missing = False
    rows = session.execute(
        select(CallCostComponent).where(
            CallCostComponent.call_id == summary.call_id,
            CallCostComponent.restaurant_id == summary.restaurant_id,
            CallCostComponent.native_amount.is_not(None),
            CallCostComponent.reporting_amount.is_(None),
        )
    ).scalars().all()
    for row in rows:
        currency = str(row.native_currency or "").upper()
        reporting = str(row.reporting_currency or REPORTING_CURRENCY).upper()
        observed = row.observed_at or row.calculated_at
        fx = _fx(session, observed, currency, reporting)
        if fx is None:
            missing = True
            continue
        row.reporting_amount = Decimal(str(row.native_amount)) * fx
        row.reporting_currency = reporting
    return missing


def _has_missing_reporting_amount(session, summary: CallEconomics) -> bool:
    return session.execute(
        select(CallCostComponent.id).where(
            CallCostComponent.call_id == summary.call_id,
            CallCostComponent.restaurant_id == summary.restaurant_id,
            CallCostComponent.native_amount.is_not(None),
            CallCostComponent.reporting_amount.is_(None),
        ).limit(1)
    ).scalar_one_or_none() is not None


def _reconcile_messages(session, summary, client) -> None:
    rows = session.execute(
        select(MessageDelivery).join(
            NotificationEvent,
            (NotificationEvent.restaurant_id == MessageDelivery.restaurant_id)
            & (NotificationEvent.id == MessageDelivery.event_id),
        ).where(
            MessageDelivery.restaurant_id == summary.restaurant_id,
            NotificationEvent.source_call_id == summary.call_id,
            MessageDelivery.provider_sid.is_not(None),
        )
    ).scalars().all()
    for delivery in rows:
        try:
            message = client.messages(delivery.provider_sid).fetch()
            _add_twilio_component(session, summary=summary, sid=delivery.provider_sid, call_resource=message, component_type="messaging")
        except Exception as error:
            logger.warning("twilio_message_reconcile_failed call_id=%s sid=%s error=%s", summary.call_id, delivery.provider_sid, type(error).__name__)


def reconcile_call(call_id: int, *, client=None) -> str:
    """Reconcilia una llamada y devuelve ``final``, ``pending`` o ``error``."""
    client = client or _twilio_client()
    with get_db_session() as session:
        row = session.execute(
            select(Llamada, CallEconomics).join(
                CallEconomics,
                (CallEconomics.call_id == Llamada.id) & (CallEconomics.restaurant_id == Llamada.restaurant_id),
            ).where(Llamada.id == call_id, Llamada.restaurant_id == Config.RESTAURANT_ID)
        ).one_or_none()
        if row is None:
            return "error"

        llamada, summary = row
        if not llamada.call_sid:
            summary.status = "partial"
            summary.last_error = "call_sid_missing"
            return "pending"
        if client is None:
            summary.status = "error"
            summary.last_error = "twilio_not_configured"
            summary.reconciliation_attempts = int(summary.reconciliation_attempts or 0) + 1
            attempt = min(summary.reconciliation_attempts, len(RETRY_DELAYS) - 1)
            summary.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=RETRY_DELAYS[attempt])
            return "error"
        try:
            resource = client.calls(llamada.call_sid).fetch()
            observed_date = (getattr(resource, "end_time", None) or llamada.finalizada_en or datetime.now(timezone.utc)).date()
            refresh_fx_rate(observed_date)
            _hydrate_reporting_amounts(session, summary)
            duration = _decimal(getattr(resource, "duration", None))
            if duration is not None:
                summary.twilio_duration_seconds = duration
                summary.twilio_billed_minutes = (duration / Decimal("60")).to_integral_value(rounding=ROUND_CEILING)
            priced = _add_twilio_component(
                session,
                summary=summary,
                sid=llamada.call_sid,
                call_resource=resource,
                client=client,
            )
            # Una transferencia crea legs hijos con coste propio.
            children_priced = True
            try:
                children = client.calls.list(parent_call_sid=llamada.call_sid)
            except TypeError:
                children = []
            for child in children:
                try:
                    child_resource = client.calls(child.sid).fetch()
                except Exception as child_error:
                    logger.warning("twilio_child_call_reconcile_failed call_id=%s sid=%s error=%s", call_id, child.sid, type(child_error).__name__)
                    children_priced = False
                    continue
                if not _add_twilio_component(
                    session,
                    summary=summary,
                    sid=child.sid,
                    call_resource=child_resource,
                    client=client,
                ):
                    children_priced = False
            _reconcile_messages(session, summary, client)
            summary.reconciliation_attempts = int(summary.reconciliation_attempts or 0) + 1
            summary.calculated_at = datetime.now(timezone.utc)
            _hydrate_reporting_amounts(session, summary)
            missing_reporting = _has_missing_reporting_amount(session, summary)
            if priced and children_priced and not missing_reporting:
                summary.next_attempt_at = None
                summary.last_error = None
                summary.reconciled_at = datetime.now(timezone.utc)
            else:
                attempt = min(summary.reconciliation_attempts, len(RETRY_DELAYS) - 1)
                summary.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=RETRY_DELAYS[attempt])
            EconomicsService.recalculate_summary(session, summary)
            return "final" if priced else "pending"
        except Exception as error:
            # Twilio devuelve 404 cuando el SID ya no existe en la cuenta
            # configurada (por ejemplo, llamadas históricas de una cuenta
            # anterior o registros eliminados). Reintentar indefinidamente no
            # puede hacer aparecer un recurso inexistente; conservamos la
            # duración local y dejamos el componente Twilio explícitamente
            # desconocido para no presentarlo como un fallo transitorio.
            status_code = getattr(error, "status", None)
            if status_code == 404:
                summary.status = "partial"
                summary.last_error = "twilio_call_not_found"
                summary.next_attempt_at = None
                summary.calculated_at = datetime.now(timezone.utc)
                EconomicsService.recalculate_summary(session, summary)
                logger.warning("twilio_call_not_found call_id=%s sid=%s", call_id, llamada.call_sid)
                return "pending"
            summary.status = "error"
            summary.reconciliation_attempts = int(summary.reconciliation_attempts or 0) + 1
            summary.last_error = type(error).__name__
            attempt = min(summary.reconciliation_attempts, len(RETRY_DELAYS) - 1)
            summary.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=RETRY_DELAYS[attempt])
            logger.exception("twilio_call_reconcile_failed call_id=%s error=%s", call_id, type(error).__name__)
            return "error"


def reconcile_call_sid(call_sid: str) -> str:
    """Resuelve el identificador operativo y reconcilia sin bloquear Twilio."""

    if not call_sid:
        return "error"
    with get_db_session() as session:
        call_id = session.execute(
            select(Llamada.id).where(
                Llamada.restaurant_id == Config.RESTAURANT_ID,
                Llamada.call_sid == call_sid,
            ).order_by(Llamada.id.desc()).limit(1)
        ).scalar_one_or_none()
    return reconcile_call(call_id) if call_id is not None else "error"


def reconcile_due(*, limit: int = 50) -> dict[str, int]:
    """Procesa lotes pendientes; el endpoint/job puede invocarlo repetidamente."""
    now = datetime.now(timezone.utc)
    # La cotización es un dato externo eventual y se refresca fuera del
    # WebSocket; si ECB no responde, los importes nativos siguen auditables.
    refresh_fx_rate(now.date())
    with get_db_session() as session:
        ids = session.execute(
            select(CallEconomics.call_id)
            .where(
                CallEconomics.restaurant_id == Config.RESTAURANT_ID,
                CallEconomics.status.in_(("pending", "partial", "provisional", "error")),
                CallEconomics.next_attempt_at.is_not(None),
                CallEconomics.next_attempt_at <= now,
            )
            .order_by(CallEconomics.created_at.asc())
            .with_for_update(skip_locked=True)
            .limit(limit)
        ).scalars().all()
    result = {"claimed": len(ids), "final": 0, "pending": 0, "error": 0}
    for call_id in ids:
        state = reconcile_call(call_id)
        result[state] = result.get(state, 0) + 1
    return result
