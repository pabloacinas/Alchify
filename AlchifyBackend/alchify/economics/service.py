"""Ledger económico por llamada.

La captura se mantiene deliberadamente desacoplada del camino de audio. El
controlador puede acumular eventos aunque la base de datos esté temporalmente
indisponible y el cierre nunca propaga un error de medición a Twilio.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import (
    CallAIUsageEvent,
    CallCostComponent,
    CallEconomics,
    FxRate,
    Llamada,
    PricingCatalog,
)


logger = logging.getLogger(__name__)
METHODOLOGY_VERSION = "call-economics-v2"
REPORTING_CURRENCY = "EUR"
MICRO = Decimal("0.000000000001")


class RuntimeCallTracker:
    """Atribuye el tiempo de un proceso entre llamadas concurrentes.

    Cloud Run factura el intervalo de la instancia mientras existe al menos
    una petición activa. Como una instancia puede llevar varias llamadas, se
    reparte cada intervalo a partes iguales y se conserva el reparto bruto
    para reconciliarlo después con Monitoring/Billing.
    """

    def __init__(self):
        self._active: dict[int, dict[str, Any]] = {}
        self._last_tick = time.monotonic()

    def _tick(self) -> None:
        now = time.monotonic()
        elapsed = max(0.0, now - self._last_tick)
        self._last_tick = now
        if not self._active or elapsed <= 0:
            return
        active_count = len(self._active)
        share = Decimal(str(elapsed)) / Decimal(len(self._active))
        for state in self._active.values():
            state["peak_concurrency"] = max(state.get("peak_concurrency", 1), active_count)
            state["seconds"] += share
            state["cpu_seconds"] += share * state["cpu"]
            state["memory_gib_seconds"] += share * state["memory"]

    def register(self, call_id: int, *, cpu: Decimal, memory: Decimal) -> None:
        self._tick()
        self._active.setdefault(int(call_id), {
            "started_monotonic": time.monotonic(),
            "seconds": Decimal("0"),
            "cpu_seconds": Decimal("0"),
            "memory_gib_seconds": Decimal("0"),
            "cpu": cpu,
            "memory": memory,
            "peak_concurrency": 1,
        })

    def unregister(self, call_id: int) -> dict[str, Any]:
        self._tick()
        state = self._active.pop(int(call_id), None)
        if state is None:
            return {"seconds": Decimal("0"), "cpu_seconds": Decimal("0"), "memory_gib_seconds": Decimal("0"), "peak_concurrency": 0}
        return {key: state[key] for key in ("seconds", "cpu_seconds", "memory_gib_seconds", "peak_concurrency")}


runtime_call_tracker = RuntimeCallTracker()


def _dump(value: Any) -> dict:
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", exclude_none=True)
    if hasattr(value, "dict"):
        return value.dict(exclude_none=True)
    if isinstance(value, dict):
        return value
    return {}


def _get(mapping: dict, *keys: str, default=None):
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return default


def _int(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def _modality(value: Any) -> str:
    raw = getattr(value, "value", value)
    return str(raw or "").upper().split(".")[-1]


def _modality_counts(items: Any) -> dict[str, int]:
    result: dict[str, int] = {}
    for item in items or []:
        data = _dump(item)
        modality = _modality(_get(data, "modality", "modalityType"))
        count = _int(_get(data, "token_count", "tokenCount"))
        if modality:
            result[modality] = result.get(modality, 0) + count
    return result


def normalize_usage_message(message: Any) -> dict[str, Any] | None:
    """Normaliza ``LiveServerMessage.usage_metadata`` sin asumir nombres viejos."""

    metadata = getattr(message, "usage_metadata", None)
    if metadata is None and isinstance(message, dict):
        metadata = message.get("usage_metadata") or message.get("usageMetadata")
    if metadata is None:
        return None
    data = _dump(metadata)
    prompt = _modality_counts(_get(data, "prompt_tokens_details", "promptTokensDetails", default=[]))
    response = _modality_counts(_get(data, "response_tokens_details", "responseTokensDetails", default=[]))
    cache = _modality_counts(_get(data, "cache_tokens_details", "cacheTokensDetails", default=[]))
    return {
        "input_text_tokens": prompt.get("TEXT", 0),
        "input_audio_tokens": prompt.get("AUDIO", 0),
        "input_video_tokens": prompt.get("VIDEO", 0) + prompt.get("IMAGE", 0),
        "output_text_tokens": response.get("TEXT", 0),
        "output_audio_tokens": response.get("AUDIO", 0),
        "output_video_tokens": response.get("VIDEO", 0) + response.get("IMAGE", 0),
        "cached_tokens": _int(_get(data, "cached_content_token_count", "cachedContentTokenCount")) or sum(cache.values()),
        "tool_use_prompt_tokens": _int(_get(data, "tool_use_prompt_token_count", "toolUsePromptTokenCount")),
        "thoughts_tokens": _int(_get(data, "thoughts_token_count", "thoughtsTokenCount")),
        "total_tokens": _int(_get(data, "total_token_count", "totalTokenCount")),
        "raw_usage": data,
    }


@dataclass
class UsageSession:
    session_index: int
    connection_id: str
    events: list[dict[str, Any]] = field(default_factory=list)
    last_signature: str | None = None
    last_cumulative: dict[str, int] = field(default_factory=dict)


class CallEconomicsRecorder:
    """Acumulador ligero usado por el loop Live.

    ``record_usage_message`` no hace I/O. El cierre de la llamada persiste el
    lote completo en una transacción independiente y, si falla, deja el error
    en logs para que el backfill pueda reintentarlo.
    """

    def __init__(
        self,
        *,
        call_id: int | None,
        restaurant_id: str,
        model: str,
        region: str,
        service: str = "vertex-ai-live",
    ):
        # Un prewarm de Gemini empieza durante /voice, antes de que /media
        # cree la fila ``llamadas``. Conservamos su usage_metadata en memoria
        # y lo vinculamos al id real cuando llega Media Stream.
        self.call_id = int(call_id) if call_id is not None else None
        self.restaurant_id = restaurant_id
        self.model = model
        self.region = region
        self.service = service
        self.sessions: dict[int, UsageSession] = {}
        self._event_sequence = 0
        self.errors: list[str] = []
        self.runtime_allocation: dict[str, Any] = {}

    def bind_call(self, call_id: int, *, restaurant_id: str | None = None) -> None:
        """Asocia de forma segura una captura iniciada durante el prewarm."""

        normalized_id = int(call_id)
        if self.call_id is not None and self.call_id != normalized_id:
            raise ValueError("El recorder económico ya está asociado a otra llamada")
        self.call_id = normalized_id
        if restaurant_id:
            self.restaurant_id = restaurant_id

    def start_session(self, session_index: int, connection_id: str | None = None) -> None:
        self.sessions.setdefault(
            int(session_index),
            UsageSession(int(session_index), connection_id or uuid.uuid4().hex),
        )

    def record_usage_message(self, message: Any, *, session_index: int) -> bool:
        normalized = normalize_usage_message(message)
        if normalized is None:
            return False
        self.start_session(session_index)
        session = self.sessions[int(session_index)]
        signature = json.dumps(normalized.get("raw_usage") or {}, sort_keys=True, separators=(",", ":"), default=str)
        # Algunos transportes reenvían el mismo mensaje de fin de turno. Se
        # conserva una sola observación para no facturarla dos veces.
        if signature == session.last_signature:
            return False
        session.last_signature = signature
        counters = {
            key: int(normalized.get(key) or 0)
            for key in (
                "input_text_tokens", "output_text_tokens", "input_audio_tokens",
                "output_audio_tokens", "input_video_tokens", "output_video_tokens",
                "cached_tokens", "tool_use_prompt_tokens", "thoughts_tokens", "total_tokens",
            )
        }
        previous_total = session.last_cumulative.get("total_tokens", 0)
        # usage_metadata de Live puede ser acumulativo dentro de una sesión.
        # Guardamos el payload bruto, pero convertimos los contadores a delta
        # cuando el total es monótono; si el proveedor reinicia el contador,
        # se interpreta como una medición independiente.
        if counters["total_tokens"] > 0 and counters["total_tokens"] >= previous_total and previous_total > 0:
            for key, value in counters.items():
                counters[key] = max(0, value - session.last_cumulative.get(key, 0))
        session.last_cumulative = {
            key: int(normalized.get(key) or 0) for key in counters
        }
        event = {
            **normalized,
            **counters,
            "event_index": self._event_sequence,
            "observed_at": datetime.now(timezone.utc),
        }
        self._event_sequence += 1
        session.events.append(event)
        return True

    def export(self) -> dict[str, Any]:
        def json_event(event: dict[str, Any]) -> dict[str, Any]:
            return {
                key: (value.isoformat() if isinstance(value, datetime) else value)
                for key, value in event.items()
            }

        return {
            "call_id": self.call_id,
            "restaurant_id": self.restaurant_id,
            "model": self.model,
            "region": self.region,
            "service": self.service,
            "sessions": [
                {
                    "session_index": session.session_index,
                    "connection_id": session.connection_id,
                    "events": [json_event(event) for event in session.events],
                }
                for session in sorted(self.sessions.values(), key=lambda row: row.session_index)
            ],
            "errors": list(self.errors),
            "runtime_allocation": dict(self.runtime_allocation),
        }

    @property
    def event_count(self) -> int:
        return sum(len(session.events) for session in self.sessions.values())

    @property
    def pricing_complete(self) -> bool:
        """Indica si cada observación con tokens trae un desglose facturable.

        El total bruto se conserva aunque falte el detalle por modalidad, pero
        no se declara una llamada ``final`` porque no sería posible asignar
        con precisión texto frente a audio.
        """

        events = [event for session in self.sessions.values() for event in session.events]
        if not events:
            return False
        modalities = (
            "input_text_tokens", "output_text_tokens", "input_audio_tokens",
            "output_audio_tokens", "input_video_tokens", "output_video_tokens",
        )
        for event in events:
            if int(event.get("total_tokens") or 0) > 0 and not any(int(event.get(key) or 0) for key in modalities):
                return False
        return True


def _round_money(value: Decimal | None) -> Decimal:
    return (value or Decimal("0")).quantize(MICRO, rounding=ROUND_HALF_UP)


def _fx(session, observed_at: datetime | None, base: str, quote: str) -> Decimal | None:
    if base == quote:
        return Decimal("1")
    observed_date = (observed_at or datetime.now(timezone.utc)).date()
    row = session.execute(
        select(FxRate.rate)
        .where(
            FxRate.base_currency == base,
            FxRate.quote_currency == quote,
            FxRate.rate_date <= observed_date,
        )
        .order_by(FxRate.rate_date.desc())
        .limit(1)
    ).scalar_one_or_none()
    return Decimal(str(row)) if row is not None else None


def _pricing_row(session, *, provider: str, service: str, model: str | None, region: str | None, metric: str, at: datetime):
    base = [
        PricingCatalog.provider == provider,
        PricingCatalog.service == service,
        PricingCatalog.metric == metric,
        and_(PricingCatalog.effective_from <= at, (PricingCatalog.effective_to.is_(None) | (PricingCatalog.effective_to > at))),
    ]
    # Primero se intenta una tarifa específica de modelo/región; si el
    # catálogo solo tiene una tarifa genérica (NULL), se usa como fallback.
    exact = list(base)
    exact.append(PricingCatalog.model == model if model is not None else PricingCatalog.model.is_(None))
    exact.append(PricingCatalog.region == region if region is not None else PricingCatalog.region.is_(None))
    row = session.execute(select(PricingCatalog).where(*exact).order_by(PricingCatalog.effective_from.desc(), PricingCatalog.id.desc()).limit(1)).scalar_one_or_none()
    if row is not None:
        return row
    generic = list(base)
    generic.append(PricingCatalog.model.is_(None))
    generic.append(PricingCatalog.region.is_(None))
    return session.execute(select(PricingCatalog).where(*generic).order_by(PricingCatalog.effective_from.desc(), PricingCatalog.id.desc()).limit(1)).scalar_one_or_none()


class EconomicsService:
    """Persistencia y cálculo del resumen, segura frente a fallos secundarios."""

    def initialize_call(self, session, llamada: Llamada) -> None:
        session.add(CallEconomics(
            call_id=llamada.id,
            restaurant_id=llamada.restaurant_id,
            methodology_version=METHODOLOGY_VERSION,
            runtime_snapshot={},
            audit_metadata={"created_by": "voice"},
        ))

    def persist_final(
        self,
        *,
        call_id: int,
        restaurant_id: str,
        local_duration_seconds: Decimal | float | None,
        finalizada_en: datetime,
        runtime_snapshot: dict[str, Any] | None,
        recorder: CallEconomicsRecorder | None,
    ) -> None:
        """Guarda uso bruto y recalcula componentes conocidos en una transacción."""

        try:
            with get_db_session() as session:
                summary = session.execute(
                    select(CallEconomics).where(CallEconomics.call_id == call_id, CallEconomics.restaurant_id == restaurant_id)
                ).scalar_one_or_none()
                if summary is None:
                    summary = CallEconomics(call_id=call_id, restaurant_id=restaurant_id, methodology_version=METHODOLOGY_VERSION)
                    session.add(summary)
                    session.flush()
                summary.local_duration_seconds = Decimal(str(local_duration_seconds or 0))
                snapshot = dict(runtime_snapshot or {})
                if recorder is not None:
                    snapshot["runtime_allocation"] = dict(recorder.runtime_allocation)
                    snapshot["usage_event_count"] = recorder.event_count
                    snapshot["usage_capture_errors"] = list(recorder.errors)
                summary.runtime_snapshot = snapshot
                audit_metadata = {
                    **dict(summary.audit_metadata or {}),
                    "usage_capture": recorder.export() if recorder is not None else None,
                }
                summary.calculated_at = datetime.now(timezone.utc)
                summary.next_attempt_at = datetime.now(timezone.utc)
                summary.reconciliation_attempts = int(summary.reconciliation_attempts or 0)
                if recorder is not None:
                    self._persist_usage(session, recorder, finalizada_en)
                    unpriced_metrics = self._persist_gemini_components(session, summary, recorder, finalizada_en)
                    self._persist_cloud_run_components(session, summary, recorder, finalizada_en)
                    audit_metadata["usage_pricing_complete"] = recorder.pricing_complete and not unpriced_metrics
                    audit_metadata["unpriced_gemini_metrics"] = sorted(unpriced_metrics)
                else:
                    audit_metadata["usage_pricing_complete"] = False
                summary.audit_metadata = audit_metadata
                self.recalculate_summary(session, summary)
        except Exception as error:  # métricas nunca deben romper la llamada
            logger.exception("call_economics_persist_failed call_id=%s error=%s", call_id, type(error).__name__)

    def _persist_usage(self, session, recorder: CallEconomicsRecorder, observed_at: datetime) -> None:
        for usage_session in recorder.sessions.values():
            for event in usage_session.events:
                raw = event.get("raw_usage") or {}
                event_key = (recorder.call_id, usage_session.session_index, int(event["event_index"]))
                exists = session.execute(
                    select(CallAIUsageEvent.id).where(
                        CallAIUsageEvent.restaurant_id == recorder.restaurant_id,
                        CallAIUsageEvent.call_id == recorder.call_id,
                        CallAIUsageEvent.session_index == event_key[1],
                        CallAIUsageEvent.event_index == event_key[2],
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    continue
                session.add(CallAIUsageEvent(
                    call_id=recorder.call_id,
                    restaurant_id=recorder.restaurant_id,
                    session_index=usage_session.session_index,
                    connection_id=usage_session.connection_id,
                    event_index=event_key[2],
                    model=recorder.model,
                    region=recorder.region,
                    observed_at=event.get("observed_at") or observed_at,
                    input_text_tokens=event["input_text_tokens"],
                    output_text_tokens=event["output_text_tokens"],
                    input_audio_tokens=event["input_audio_tokens"],
                    output_audio_tokens=event["output_audio_tokens"],
                    input_video_tokens=event["input_video_tokens"],
                    output_video_tokens=event["output_video_tokens"],
                    cached_tokens=event["cached_tokens"],
                    tool_use_prompt_tokens=event["tool_use_prompt_tokens"],
                    thoughts_tokens=event["thoughts_tokens"],
                    total_tokens=event["total_tokens"],
                    raw_usage=raw,
                ))

    def _persist_gemini_components(self, session, summary: CallEconomics, recorder: CallEconomicsRecorder, observed_at: datetime) -> set[str]:
        totals = {key: 0 for key in ("input_text_tokens", "output_text_tokens", "input_audio_tokens", "output_audio_tokens", "input_video_tokens", "output_video_tokens", "cached_tokens", "tool_use_prompt_tokens", "thoughts_tokens")}
        for usage_session in recorder.sessions.values():
            for event in usage_session.events:
                for key in totals:
                    totals[key] += int(event.get(key) or 0)
        metric_names = {
            "input_text_tokens": "input_text_tokens",
            "output_text_tokens": "output_text_tokens",
            "input_audio_tokens": "input_audio_tokens",
            "output_audio_tokens": "output_audio_tokens",
            "input_video_tokens": "input_video_tokens",
            "output_video_tokens": "output_video_tokens",
        }
        unpriced_metrics: set[str] = set()
        for key, metric in metric_names.items():
            quantity = Decimal(totals[key])
            if quantity <= 0:
                continue
            row = _pricing_row(session, provider="google", service=recorder.service, model=recorder.model, region=recorder.region, metric=metric, at=observed_at)
            if row is None:
                unpriced_metrics.add(metric)
                continue
            amount = (quantity / Decimal("1000000")) * Decimal(str(row.unit_rate))
            idem = f"{recorder.service}:{recorder.call_id}:{metric}:{observed_at.date()}:{row.id}"
            existing = session.execute(select(CallCostComponent.id).where(CallCostComponent.restaurant_id == summary.restaurant_id, CallCostComponent.idempotency_key == idem)).scalar_one_or_none()
            if existing is not None:
                continue
            fx = _fx(session, observed_at, str(row.currency), REPORTING_CURRENCY)
            session.add(CallCostComponent(
                call_id=summary.call_id,
                restaurant_id=summary.restaurant_id,
                component_type="voice",
                provider="google",
                service=recorder.service,
                source_reference=f"call_ai_usage:{summary.call_id}",
                accuracy="usage_calculated",
                quantity=quantity,
                quantity_unit="token",
                unit_rate=row.unit_rate,
                native_amount=amount,
                native_currency=row.currency,
                reporting_amount=(amount * fx if fx is not None else None),
                reporting_currency=REPORTING_CURRENCY,
                cost_basis="gross",
                pricing_version=f"pricing_catalog:{row.id}",
                observed_at=observed_at,
                raw_metadata={"metric": metric, "model": recorder.model, "region": recorder.region, "service": recorder.service, "source_url": row.source_url},
                idempotency_key=idem,
            ))
        return unpriced_metrics

    def _persist_cloud_run_components(self, session, summary: CallEconomics, recorder: CallEconomicsRecorder, observed_at: datetime) -> None:
        allocation = recorder.runtime_allocation or {}
        metrics = (
            ("cpu_seconds", "cpu_active_seconds", "vCPU_second"),
            ("memory_gib_seconds", "memory_active_gib_seconds", "GiB_second"),
            # Cloud Run request-based billing has a small per-request charge.
            # The count is exact (one HTTP/WebSocket request per call), while
            # the monetary allocation remains explicitly estimated alongside
            # CPU/memory.
            ("request_count", "requests", "1M_request"),
        )
        for source_key, metric, unit in metrics:
            try:
                default_quantity = "1" if source_key == "request_count" else "0"
                quantity = Decimal(str(allocation.get(source_key, default_quantity)))
            except (InvalidOperation, TypeError, ValueError):
                quantity = Decimal("0")
            if quantity <= 0:
                continue
            row = _pricing_row(
                session,
                provider="google",
                service="cloud-run",
                model=None,
                region=Config.GCP_LOCATION,
                metric=metric,
                at=observed_at,
            )
            if row is None:
                continue
            divisor = Decimal("1000000") if unit.startswith("1M_") else Decimal("1")
            amount = (quantity / divisor) * Decimal(str(row.unit_rate))
            idem = f"cloud-run:{summary.call_id}:{metric}:{observed_at.date()}:{row.id}"
            if session.execute(select(CallCostComponent.id).where(CallCostComponent.restaurant_id == summary.restaurant_id, CallCostComponent.idempotency_key == idem)).scalar_one_or_none() is not None:
                continue
            fx = _fx(session, observed_at, str(row.currency), REPORTING_CURRENCY)
            session.add(CallCostComponent(
                call_id=summary.call_id,
                restaurant_id=summary.restaurant_id,
                component_type="infrastructure",
                provider="google",
                service="cloud-run",
                source_reference=str(allocation.get("instance_id") or "process-runtime"),
                accuracy="allocated_estimate",
                quantity=quantity,
                quantity_unit=unit,
                unit_rate=row.unit_rate,
                native_amount=amount,
                native_currency=row.currency,
                reporting_amount=(amount * fx if fx is not None else None),
                reporting_currency=REPORTING_CURRENCY,
                cost_basis="gross",
                pricing_version=f"pricing_catalog:{row.id}",
                observed_at=observed_at,
                raw_metadata={"allocation": allocation, "concurrency_method": "equal_share_active_calls"},
                idempotency_key=idem,
            ))

    @staticmethod
    def recalculate_summary(session, summary: CallEconomics) -> None:
        rows = session.execute(select(CallCostComponent).where(CallCostComponent.call_id == summary.call_id, CallCostComponent.restaurant_id == summary.restaurant_id)).scalars().all()
        usage_count = session.execute(
            select(func.count(CallAIUsageEvent.id)).where(
                CallAIUsageEvent.call_id == summary.call_id,
                CallAIUsageEvent.restaurant_id == summary.restaurant_id,
            )
        ).scalar_one()
        gross_rows = [row for row in rows if row.cost_basis == "gross"]
        net_rows = [row for row in rows if row.cost_basis == "net"]
        voice = sum((Decimal(str(row.reporting_amount or 0)) for row in gross_rows if row.component_type == "voice"), Decimal("0"))
        messaging = sum((Decimal(str(row.reporting_amount or 0)) for row in gross_rows if row.component_type == "messaging"), Decimal("0"))
        allocated = sum((Decimal(str(row.reporting_amount or 0)) for row in gross_rows if row.accuracy in {"allocated_estimate", "billing_reconciled"} and row.component_type not in {"voice", "messaging"}), Decimal("0"))
        missing = any(row.reporting_amount is None and row.accuracy != "unknown" for row in gross_rows)
        summary.voice_direct_cost = _round_money(voice)
        summary.linked_messaging_cost = _round_money(messaging)
        summary.direct_cost = _round_money(voice + messaging)
        summary.allocated_cost = _round_money(allocated)
        summary.total_call_cost = _round_money(voice + allocated)
        summary.interaction_total_cost = _round_money(voice + messaging + allocated)
        duration = Decimal(str(summary.twilio_duration_seconds or summary.local_duration_seconds or 0))
        summary.cost_per_minute = _round_money(summary.total_call_cost / (duration / Decimal("60"))) if duration > 0 else None
        if net_rows and all(row.reporting_amount is not None for row in net_rows):
            reconciled_total = sum((Decimal(str(row.reporting_amount)) for row in net_rows), Decimal("0"))
            summary.reconciled_total_call_cost = _round_money(reconciled_total)
            summary.reconciled_cost_per_minute = (
                _round_money(reconciled_total / (duration / Decimal("60")))
                if duration > 0 else None
            )
        else:
            summary.reconciled_total_call_cost = None
            summary.reconciled_cost_per_minute = None
        # Sin usage_metadata no podemos afirmar que el consumo de Vertex sea
        # completo (caso habitual del backfill histórico); se conserva como
        # parcial aunque Twilio ya haya entregado su precio.
        usage_pricing_complete = bool((summary.audit_metadata or {}).get("usage_pricing_complete", False))
        if missing or summary.twilio_duration_seconds is None or usage_count == 0 or not usage_pricing_complete:
            summary.status = "partial"
        elif summary.reconciled_at is not None:
            # Twilio price/duration and at least one complete Live usage event
            # are present.  ``reconciled_at`` is only set by the asynchronous
            # provider reconciliation, so this is the definitive state for
            # the gross operational ledger.
            summary.status = "final"
        elif summary.status != "error":
            summary.status = "provisional"


def runtime_snapshot(*, service: str | None = None, revision: str | None = None, cpu: str | None = None, memory: str | None = None, concurrency: int | None = None, billing: str = "request") -> dict[str, Any]:
    return {
        "service": service,
        "revision": revision,
        "cpu": cpu,
        "memory": memory,
        "concurrency": concurrency,
        "billing": billing,
        "region": Config.GCP_LOCATION,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }


def stable_connection_id(call_id: int | str | None, session_index: int) -> str:
    return hashlib.sha256(f"{call_id}:{session_index}:{uuid.uuid4().hex}".encode()).hexdigest()[:32]
