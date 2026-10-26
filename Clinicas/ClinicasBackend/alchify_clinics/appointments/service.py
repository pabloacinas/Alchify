"""Single-agenda appointments. All writes serialize on the clinic row."""
import hashlib
import json
import secrets, re
from datetime import datetime, timedelta, timezone, date, time
from zoneinfo import ZoneInfo
from sqlalchemy import select
from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    Clinic,
    Cita,
    AppointmentOperation,
    ClinicSchedulePeriod,
    ClinicScheduleException,
    NotificationEvent,
    PushDelivery,
    PushSubscription,
    MessageDelivery,
    AuditLog,
)
from .domain import AppointmentDomainError


def phone(value):
    v = re.sub(r"[^0-9+]", "", str(value or ""))
    if v.startswith("+34"):
        v = v[3:]
    if v.startswith("0034"):
        v = v[4:]
    if len(v) != 9 or not v.isdigit():
        raise AppointmentDomainError(
            "telefono_invalido", "Indica un teléfono español válido."
        )
    return v


def payload(row):
    return {
        c.name: (
            getattr(row, c.name).isoformat()
            if isinstance(getattr(row, c.name), datetime)
            else getattr(row, c.name)
        )
        for c in Cita.__table__.columns
    }


def local_instant(day, hour, zone):
    try:
        naive = datetime.fromisoformat(f"{day}T{hour}")
    except (ValueError, TypeError) as error:
        raise AppointmentDomainError(
            "fecha_invalida", "Indica una fecha y hora válidas."
        ) from error
    if naive.tzinfo is not None:
        raise AppointmentDomainError(
            "fecha_invalida", "La hora debe expresarse en la zona local de la clínica."
        )
    tz = ZoneInfo(zone)
    first = naive.replace(tzinfo=tz, fold=0)
    second = naive.replace(tzinfo=tz, fold=1)
    if (
        first.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None) != naive
        or first.utcoffset() != second.utcoffset()
    ):
        raise AppointmentDomainError(
            "fecha_invalida", "Hora inexistente o ambigua por cambio horario."
        )
    return first.astimezone(timezone.utc)


class ServicioCitasReal:
    def __init__(self, actor=None):
        self.actor = actor
        self.db = self
        self.source_call_id = None

    def _clinic(self, db, lock=False):
        q = select(Clinic).where(Clinic.id == Config.CLINIC_ID)
        c = db.scalar(q.with_for_update() if lock else q)
        if c is None or not c.active:
            raise AppointmentDomainError(
                "clinica_no_disponible", "Clínica no disponible."
            )
        return c

    def _validate(self, db, c, start, end, exclude=None, origin="voz"):
        now = datetime.now(timezone.utc)
        minutes = (
            (
                c.booking_notice_minutes
                if c.booking_notice_minutes is not None
                else Config.MIN_BOOKING_NOTICE_MINUTES
            )
            if c.booking_notice_enabled is not False
            else 0
        )
        if start < now + timedelta(minutes=minutes if origin != "aplicacion" else 0):
            raise AppointmentDomainError(
                "fecha_hora_pasada", "La fecha no cumple la antelación mínima."
            )
        z = ZoneInfo(c.timezone)
        local = start.astimezone(z)
        finish = end.astimezone(z)
        ex = db.scalars(
            select(ClinicScheduleException).where(
                ClinicScheduleException.clinic_id == c.id,
                ClinicScheduleException.service_date == local.date(),
                ClinicScheduleException.period_type == "appointments",
            )
        ).all()
        periods = (
            ex
            or db.scalars(
                select(ClinicSchedulePeriod).where(
                    ClinicSchedulePeriod.clinic_id == c.id,
                    ClinicSchedulePeriod.weekday == local.weekday(),
                    ClinicSchedulePeriod.period_type == "appointments",
                )
            ).all()
        )
        if ex and any(v.closed for v in ex):
            periods = []
        if local.date() != finish.date() or not any(
            not getattr(v, "closed", False)
            and v.start_time <= local.time()
            and finish.time() <= v.end_time
            for v in periods
        ):
            raise AppointmentDomainError(
                "hora_fuera_de_horario",
                "La cita completa debe estar dentro del horario.",
            )
        overlap = select(Cita.id).where(
            Cita.clinic_id == c.id,
            Cita.estado == "confirmada",
            Cita.inicio < end,
            Cita.fin > start,
        )
        if exclude:
            overlap = overlap.where(Cita.id != exclude)
        if db.scalar(overlap) is not None:
            raise AppointmentDomainError(
                "sin_disponibilidad", "Ese horario ya está ocupado."
            )

    def list(self, telephone=None):
        with get_db_session() as db:
            q = select(Cita).where(Cita.clinic_id == Config.CLINIC_ID)
            if telephone:
                q = q.where(Cita.telefono == phone(telephone))
            return [payload(v) for v in db.scalars(q.order_by(Cita.inicio)).all()]

    def availability(self, fecha):
        try:
            requested = date.fromisoformat(fecha)
        except (ValueError, TypeError) as error:
            raise AppointmentDomainError(
                "fecha_invalida", "Indica una fecha válida."
            ) from error
        with get_db_session() as db:
            c = self._clinic(db)
            if requested < datetime.now(ZoneInfo(c.timezone)).date():
                raise AppointmentDomainError(
                    "fecha_hora_pasada", "La fecha ya ha pasado."
                )
            out = []
            for minute in range(0, 24 * 60, 15):
                try:
                    hour = f"{minute//60:02}:{minute%60:02}"
                    start = local_instant(fecha, hour, c.timezone)
                    self._validate(
                        db,
                        c,
                        start,
                        start + timedelta(minutes=c.appointment_duration_minutes),
                    )
                    out.append(hour)
                except AppointmentDomainError:
                    pass
            return {
                "fecha": fecha,
                "horas": out,
                "duracion_minutos": c.appointment_duration_minutes,
            }

    def mutate(
        self, operation, data, *, operation_key, telephone=None, origin="aplicacion"
    ):
        result = self._mutate(
            operation,
            data,
            operation_key=operation_key,
            telephone=telephone,
            origin=origin,
        )
        # Dispatch only after the appointment transaction commits. Delivery errors never undo a booking.
        try:
            from alchify_clinics.notifications.service import NotificationService

            NotificationService().dispatch_pending(limit=20)
        except Exception:
            import logging

            logging.getLogger(__name__).exception(
                "Appointment committed; notification dispatch deferred"
            )
        return result

    def _mutate(
        self, operation, data, *, operation_key, telephone=None, origin="aplicacion"
    ):
        if not operation_key or len(operation_key) > 160:
            raise AppointmentDomainError(
                "operacion_invalida", "Clave de operación obligatoria."
            )
        with get_db_session() as db:
            c = self._clinic(db, True)
            previous = db.scalar(
                select(AppointmentOperation).where(
                    AppointmentOperation.clinic_id == c.id,
                    AppointmentOperation.operation_key == operation_key,
                )
            )
            fingerprint = hashlib.sha256(
                json.dumps(
                    {
                        "operation": operation,
                        "data": data,
                        "phone": telephone,
                        "origin": origin,
                        "actor": self.actor,
                    },
                    sort_keys=True,
                    default=str,
                ).encode()
            ).hexdigest()
            if previous:
                if previous.result.get("request_hash") != fingerprint:
                    raise AppointmentDomainError(
                        "configuracion_cambiada",
                        "La clave de operación ya se usó con otros datos.",
                    )
                return previous.result["response"]
            before = None
            row = None
            if operation != "crear":
                row = db.scalar(
                    select(Cita)
                    .where(Cita.id == data["id"], Cita.clinic_id == c.id)
                    .with_for_update()
                )
                if row is None or (telephone and row.telefono != phone(telephone)):
                    raise AppointmentDomainError(
                        "cita_no_encontrada", "Cita no encontrada."
                    )
                if row.version != data.get("version"):
                    raise AppointmentDomainError(
                        "configuracion_cambiada",
                        "La cita ha cambiado. Consulta y confirma de nuevo.",
                    )
                before = payload(row)
                if row.estado not in ("confirmada", "pendiente"):
                    raise AppointmentDomainError(
                        "estado_no_modificable", "La cita no está activa."
                    )
            if operation == "cancelar":
                row.estado = "cancelada"
                event = "cancelacion"
            elif operation == "rechazar":
                row.estado = "cancelada"
                event = "rechazo"
            else:
                start = local_instant(data["fecha"], data["hora"], c.timezone)
                end = start + timedelta(minutes=c.appointment_duration_minutes)
                self._validate(db, c, start, end, row.id if row else None, origin)
                if row is None:
                    name = str(data.get("nombre", "")).strip()
                    if not name or len(name) > 160:
                        raise AppointmentDomainError(
                            "nombre_invalido", "Indica el nombre del paciente."
                        )
                    row = Cita(
                        clinic_id=c.id,
                        nombre=name,
                        telefono=phone(telephone or data.get("telefono")),
                        codigo_confirmacion=secrets.token_hex(4).upper(),
                        origen=origin,
                        version=1,
                    )
                    db.add(row)
                    event = "alta"
                else:
                    event = "aceptacion" if operation == "aceptar" else "modificacion"
                    row.version += 1
                row.inicio = start
                row.fin = end
                row.estado = (
                    "pendiente"
                    if operation == "crear"
                    and origin != "aplicacion"
                    and (
                        c.appointments_require_confirmation
                        if c.appointments_require_confirmation is not None
                        else Config.APPOINTMENTS_REQUIRE_CONFIRMATION
                    )
                    else "confirmada"
                )
                if row.estado == "pendiente":
                    event = "solicitud"
            if operation in ("cancelar", "rechazar"):
                row.version += 1
            db.flush()
            result = {
                "exito": True,
                "estado": row.estado,
                "cita": payload(row),
                "cita_id": row.id,
                "codigo": row.codigo_confirmacion,
            }
            eventrow = NotificationEvent(
                clinic_id=c.id,
                appointment_id=row.id,
                event_type=event,
                origin=origin,
                snapshot=result["cita"],
                dedup_key=operation_key,
                source_call_id=self.source_call_id,
            )
            db.add(eventrow)
            db.flush()
            for subscription in db.scalars(
                select(PushSubscription).where(
                    PushSubscription.clinic_id == c.id,
                    PushSubscription.active.is_(True),
                )
            ).all():
                db.add(
                    PushDelivery(
                        clinic_id=c.id,
                        event_id=eventrow.id,
                        subscription_id=subscription.id,
                    )
                )
            if (
                Config.MESSAGE_CHANNEL in ("sms", "whatsapp")
                and row.estado != "pendiente"
            ):
                zone = ZoneInfo(c.timezone)
                local = row.inicio.astimezone(zone)
                message = {
                    **result["cita"],
                    "event_type": event,
                    "fecha": local.strftime("%Y-%m-%d"),
                    "hora": local.strftime("%H:%M"),
                }
                db.add(
                    MessageDelivery(
                        clinic_id=c.id,
                        event_id=eventrow.id,
                        channel=Config.MESSAGE_CHANNEL,
                        payload=message,
                    )
                )
            db.add(
                AuditLog(
                    clinic_id=c.id,
                    username_snapshot=self.actor
                    or f"{origin}:{telephone or row.telefono}",
                    action="appointment." + operation,
                    entity_type="appointment",
                    entity_id=str(row.id),
                    before_snapshot=before,
                    after_snapshot=result["cita"],
                )
            )
            db.add(
                AppointmentOperation(
                    clinic_id=c.id,
                    operation_key=operation_key,
                    result={"request_hash": fingerprint, "response": result},
                )
            )
            return result
