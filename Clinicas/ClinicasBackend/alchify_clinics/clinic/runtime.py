from functools import lru_cache

"""Clinic snapshot and private local/GCS resource access."""
from dataclasses import dataclass
from datetime import date, time, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import io, hashlib
from sqlalchemy import select
from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    Clinic,
    ClinicResource,
    ClinicSchedulePeriod,
    ClinicScheduleException,
)


@dataclass(frozen=True)
class SchedulePeriod:
    weekday: int
    period_type: str
    start_time: time
    end_time: time


@dataclass(frozen=True)
class ScheduleException:
    service_date: date
    period_type: str
    closed: bool
    start_time: time | None
    end_time: time | None


def _resource_reader():
    def read(path):
        if Config.CLINIC_ASSETS_DIR:
            root = Path(Config.CLINIC_ASSETS_DIR).resolve()
            target = (root / path).resolve()
            if not target.is_relative_to(root):
                raise ValueError("Invalid resource path")
            return target.read_bytes()
        from google.cloud import storage

        return (
            storage.Client()
            .bucket(Config.CLINIC_ASSETS_BUCKET)
            .blob(path)
            .download_as_bytes()
        )

    return read


@lru_cache(maxsize=128)
def _cached_resource(clinic_id, local_dir, bucket, path, checksum):
    # A manifest SHA change invalidates documents; unchanged objects are never downloaded per audio turn.
    return _resource_reader()(path)


def _text_from_resource(raw, path, content_type=None):
    if path.lower().endswith(".pdf"):
        from pypdf import PdfReader

        return "\n".join(
            page.extract_text() or "" for page in PdfReader(io.BytesIO(raw)).pages
        )
    return raw.decode("utf-8")


def _greeting_period(timezone):
    h = datetime.now(ZoneInfo(timezone)).hour
    return (
        "buenos_dias"
        if 6 <= h < 13
        else ("buenas_tardes" if 13 <= h < 21 else "buenas_noches")
    )


def get_clinic_config():
    with get_db_session() as db:
        clinic = db.scalar(select(Clinic).where(Clinic.id == Config.CLINIC_ID))
        if not clinic or not clinic.active:
            raise RuntimeError("Clinic not configured or inactive")
        periods = db.scalars(
            select(ClinicSchedulePeriod).where(
                ClinicSchedulePeriod.clinic_id == Config.CLINIC_ID
            )
        ).all()
        exceptions = db.scalars(
            select(ClinicScheduleException).where(
                ClinicScheduleException.clinic_id == Config.CLINIC_ID
            )
        ).all()
        resources = db.scalars(
            select(ClinicResource)
            .where(
                ClinicResource.clinic_id == Config.CLINIC_ID,
                ClinicResource.enabled.is_(True),
            )
            .order_by(ClinicResource.sort_order, ClinicResource.id)
        ).all()
        # A detached scalar snapshot avoids leaking sessions into asynchronous audio.
        from types import SimpleNamespace

        result = SimpleNamespace(
            **{col.name: getattr(clinic, col.name) for col in Clinic.__table__.columns}
        )
        result.clinic_id = clinic.id
        result.schedule_periods = tuple(
            SchedulePeriod(r.weekday, r.period_type, r.start_time, r.end_time)
            for r in periods
        )
        result.schedule_exceptions = tuple(
            ScheduleException(
                r.service_date, r.period_type, r.closed, r.start_time, r.end_time
            )
            for r in exceptions
        )
        result.system_prompt_template = ""
        result.specific_instructions = ""
        result.documents_context = ""
        result.greeting_wavs = {}
        for r in resources:
            try:
                raw = _cached_resource(
                    Config.CLINIC_ID,
                    Config.CLINIC_ASSETS_DIR,
                    Config.CLINIC_ASSETS_BUCKET,
                    r.object_path,
                    r.sha256,
                )
            except Exception:
                if r.required:
                    raise
                continue
            if r.sha256 and hashlib.sha256(raw).hexdigest() != r.sha256:
                raise RuntimeError("Resource checksum mismatch")
            if r.resource_type == "greeting_audio":
                import wave

                with wave.open(io.BytesIO(raw)) as wav:
                    if wav.getnchannels() not in (1, 2):
                        raise ValueError("Invalid greeting WAV")
                period = next(
                    (
                        v
                        for v in ("buenos_dias", "buenas_tardes", "buenas_noches")
                        if v in r.object_path
                    ),
                    None,
                )
                if period:
                    result.greeting_wavs[period] = raw
                else:
                    for v in ("buenos_dias", "buenas_tardes", "buenas_noches"):
                        result.greeting_wavs.setdefault(v, raw)
            else:
                value = _text_from_resource(raw, r.object_path, r.content_type)
                if r.resource_type == "system_prompt":
                    result.system_prompt_template = value
                elif r.resource_type == "clinic_instructions":
                    result.specific_instructions += value + "\n"
                else:
                    result.documents_context += value + "\n"
        import string

        allowed = {
            "clinic_name",
            "assistant_name",
            "current_datetime",
            "weekday",
            "schedule_context",
            "documents_context",
            "specific_instructions",
        }
        for _, field, spec, conversion in string.Formatter().parse(
            result.system_prompt_template
        ):
            if field is not None and (field not in allowed or spec or conversion):
                raise RuntimeError("Invalid clinic prompt placeholder")
        if not result.system_prompt_template:
            raise RuntimeError("Clinic system prompt missing")
        if not Config.SALUDO_GRABACION and not result.greeting_wavs:
            raise RuntimeError("Recorded greeting missing")
        return result


def initialize_clinic_config():
    return get_clinic_config()
