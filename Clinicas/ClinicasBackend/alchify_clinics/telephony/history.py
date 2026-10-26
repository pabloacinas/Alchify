"""Persistencia del historial estructurado de llamadas.

Este módulo no escribe audio ni sustituye al logger técnico. Sus métodos son
síncronos para ejecutarse desde ``asyncio.to_thread`` y no bloquear el bucle
de audio de Gemini Live.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import Llamada
from alchify_clinics.config import Config
from alchify_clinics.billing.runtime import BillingUsageService
from alchify_clinics.economics.service import (
    CallEconomicsRecorder,
    EconomicsService,
    runtime_snapshot,
)


@dataclass(frozen=True)
class CallHistoryMetrics:
    """Métricas de latencia calculadas durante una llamada."""

    saludo_inicial_s: Optional[float]
    turnos_s: tuple[float, ...]

    @property
    def media_turno_s(self) -> Optional[float]:
        return (
            round(sum(self.turnos_s) / len(self.turnos_s), 2) if self.turnos_s else None
        )

    @property
    def minima_turno_s(self) -> Optional[float]:
        return round(min(self.turnos_s), 2) if self.turnos_s else None

    @property
    def maxima_turno_s(self) -> Optional[float]:
        return round(max(self.turnos_s), 2) if self.turnos_s else None


class ConversationAuditService:
    """Repositorio de escritura para sesiones y transcripciones de llamadas."""

    def iniciar_llamada(
        self,
        *,
        telefono: str,
        call_sid: str | None = None,
    ) -> int:
        with get_db_session() as session:
            llamada = Llamada(
                clinic_id=Config.CLINIC_ID,
                telefono=str(telefono or "desconocido"),
                call_sid=call_sid or None,
            )
            session.add(llamada)
            session.flush()
            # El resumen económico se crea en ``persist_final`` dentro de una
            # transacción secundaria. Nunca se mezcla con esta transacción
            # operativa: un fallo de la tabla/DB del ledger no puede impedir
            # registrar la llamada ni abrir el WebSocket.
            return llamada.id

    def obtener_estado_por_call_sid(self, call_sid: str) -> dict | None:
        """Consulta el estado persistido de una llamada por su CallSid de Twilio.

        La usa el webhook ``/voice/post-stream`` para decidir si debe colgar o
        transferir la llamada, ya que Twilio solo permite avanzar de TwiML tras
        desconectar el stream, momento en el que este proceso puede ya no ser
        el mismo que gestionó la conversación.
        """
        if not call_sid:
            return None
        with get_db_session() as session:
            llamada = (
                session.query(Llamada)
                .filter(
                    Llamada.clinic_id == Config.CLINIC_ID, Llamada.call_sid == call_sid
                )
                .order_by(Llamada.id.desc())
                .first()
            )
            if llamada is None:
                return None
            return {"estado": llamada.estado, "transferida_a": llamada.transferida_a}

    def guardar_cita(
        self,
        llamada_id: int,
        cita_id: int | None = None,
        codigo: str | None = None,
        proveedor: str | None = None,
        cita_externa_id: str | None = None,
    ) -> None:
        """Asocia la llamada a una cita y conserva su código, si existe."""

        codigo_limpio = str(codigo or "").strip() or None
        external_id = str(cita_externa_id or "").strip() or None
        if cita_id is None and not codigo_limpio and not external_id:
            return
        with get_db_session() as session:
            llamada = (
                session.query(Llamada)
                .filter(
                    Llamada.clinic_id == Config.CLINIC_ID,
                    Llamada.id == llamada_id,
                )
                .one_or_none()
            )
            if llamada is not None:
                if cita_id is not None:
                    llamada.cita_id = int(cita_id)
                if external_id:
                    llamada.cita_proveedor = str(proveedor or "external")
                    llamada.cita_externa_id = external_id
                if codigo_limpio:
                    llamada.codigo_cita = codigo_limpio

    def finalizar_llamada(
        self,
        *,
        llamada_id: int,
        estado: str,
        metrics: CallHistoryMetrics,
        log_crudo: str | None,
        log_real: str | None,
        finalizada_en: datetime | None = None,
        transferida_a: str | None = None,
        call_sid: str | None = None,
        economics_recorder: CallEconomicsRecorder | None = None,
        economics_runtime_snapshot: dict | None = None,
    ) -> None:
        ended_at = None
        started_at = None
        clinic_id = Config.CLINIC_ID
        with get_db_session() as session:
            llamada = (
                session.query(Llamada)
                .filter(
                    Llamada.clinic_id == Config.CLINIC_ID,
                    Llamada.id == llamada_id,
                )
                .one_or_none()
            )
            if llamada is None:
                return
            llamada.finalizada_en = finalizada_en or datetime.now(timezone.utc)
            llamada.estado = estado
            llamada.log_crudo = log_crudo or None
            llamada.log_real = log_real or None
            if transferida_a:
                llamada.transferida_a = transferida_a
            if call_sid and not llamada.call_sid:
                llamada.call_sid = call_sid
            llamada.latencia_saludo_inicial_s = (
                round(metrics.saludo_inicial_s, 2)
                if metrics.saludo_inicial_s is not None
                else None
            )
            llamada.latencia_media_turno_s = metrics.media_turno_s
            llamada.latencia_min_turno_s = metrics.minima_turno_s
            llamada.latencia_max_turno_s = metrics.maxima_turno_s
            llamada.numero_turnos = len(metrics.turnos_s)
            session.flush()
            ended_at = llamada.finalizada_en
            started_at = llamada.iniciada_en
            if ended_at and started_at:
                seconds = max(
                    Decimal("0"), Decimal(str((ended_at - started_at).total_seconds()))
                )
                minutes = (seconds / Decimal("60")).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                if minutes > 0:
                    reference = (
                        f"twilio:call:{llamada.call_sid or call_sid or llamada.id}"
                    )
                    BillingUsageService().record_capability(
                        "voice",
                        reference=reference,
                        source="twilio-voice",
                        quantity=minutes,
                        occurred_at=started_at,
                        details={"provider": "twilio", "call_state": estado},
                        session=session,
                    )
        if ended_at and started_at:
            try:
                local_seconds = Decimal(str((ended_at - started_at).total_seconds()))
                EconomicsService().persist_final(
                    call_id=llamada_id,
                    clinic_id=clinic_id,
                    local_duration_seconds=max(Decimal("0"), local_seconds),
                    finalizada_en=ended_at,
                    runtime_snapshot=economics_runtime_snapshot,
                    recorder=economics_recorder,
                )
            except Exception:
                import logging

                logging.getLogger(__name__).exception(
                    "call_economics_finalize_failed call_id=%s", llamada_id
                )
