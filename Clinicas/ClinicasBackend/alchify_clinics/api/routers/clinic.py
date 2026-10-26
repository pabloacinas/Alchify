from datetime import date, time
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, delete, func
from alchify_clinics.api.dependencies import get_user_context
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    Clinic,
    ClinicSchedulePeriod,
    ClinicScheduleException,
    Llamada,
    Cita,
)
from alchify_clinics.config import Config
from alchify_clinics.appointments.service import ServicioCitasReal
from alchify_clinics.clinic import documents

router = APIRouter(dependencies=[Depends(get_user_context)], tags=["Clínica"])


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=160)
    timezone: str = "Europe/Madrid"
    appointment_duration_minutes: int = Field(ge=5, le=480)
    appointments_require_confirmation: bool = False
    booking_notice_minutes: int = Field(default=0, ge=0)


class Period(BaseModel):
    weekday: int = Field(ge=0, le=6)
    period_type: Literal["opening", "appointments"] = "appointments"
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def valid(self):
        if self.start_time >= self.end_time:
            raise ValueError("Use periods within a single local day")
        return self


class ExceptionPeriod(BaseModel):
    service_date: date
    period_type: Literal["opening", "appointments"] = "appointments"
    closed: bool = False
    start_time: time | None = None
    end_time: time | None = None

    @model_validator(mode="after")
    def valid(self):
        if not self.closed and (
            self.start_time is None
            or self.end_time is None
            or self.start_time >= self.end_time
        ):
            raise ValueError("Invalid exception interval")
        return self


class Schedule(BaseModel):
    periods: list[Period]
    exceptions: list[ExceptionPeriod] = []


class Document(BaseModel):
    name: str
    content: str = Field(max_length=1000000)


class EditDocument(BaseModel):
    content: str = Field(max_length=1000000)
    version: str


@router.get("/disponibilidad")
def availability(fecha: date):
    return ServicioCitasReal().availability(fecha.isoformat())


@router.get("/ajustes")
def settings():
    with get_db_session() as db:
        c = db.scalar(select(Clinic).where(Clinic.id == Config.CLINIC_ID))
        return {k: getattr(c, k) for k in Settings.model_fields}


@router.put("/ajustes/clinica")
def update_settings(data: Settings):
    ZoneInfo(data.timezone)
    with get_db_session() as db:
        c = db.scalar(
            select(Clinic).where(Clinic.id == Config.CLINIC_ID).with_for_update()
        )
        for k, v in data.model_dump().items():
            setattr(c, k, v)
    return data


@router.get("/horario")
def schedule():
    with get_db_session() as db:
        return {
            key: [
                {
                    c.name: getattr(r, c.name)
                    for c in model.__table__.columns
                    if c.name not in ("clinic_id", "id")
                }
                for r in db.scalars(
                    select(model).where(model.clinic_id == Config.CLINIC_ID)
                ).all()
            ]
            for key, model in [
                ("periods", ClinicSchedulePeriod),
                ("exceptions", ClinicScheduleException),
            ]
        }


@router.put("/horario")
def update_schedule(data: Schedule):
    with get_db_session() as db:
        db.scalar(select(Clinic).where(Clinic.id == Config.CLINIC_ID).with_for_update())
        for model, values in [
            (ClinicSchedulePeriod, data.periods),
            (ClinicScheduleException, data.exceptions),
        ]:
            db.execute(delete(model).where(model.clinic_id == Config.CLINIC_ID))
            for v in values:
                db.add(model(clinic_id=Config.CLINIC_ID, **v.model_dump()))
    return data


@router.get("/documentos")
def document_list():
    return documents.list_documents()


@router.get("/documentos/{id}")
def document_get(id: int):
    return documents.get_document(id)


@router.post("/documentos", status_code=201)
def document_add(data: Document):
    return documents.create_document(data.name, data.content)


@router.put("/documentos/{id}")
def document_edit(id: int, data: EditDocument):
    return documents.update_document(id, data.content, data.version)


@router.delete("/documentos/{id}")
def document_delete(id: int, version: str):
    documents.delete_document(id, version)
    return {"deleted": True}


@router.get("/historial/llamadas")
def calls():
    with get_db_session() as db:
        return [
            {c.name: getattr(r, c.name) for c in Llamada.__table__.columns}
            for r in db.scalars(
                select(Llamada)
                .where(Llamada.clinic_id == Config.CLINIC_ID)
                .order_by(Llamada.iniciada_en.desc())
                .limit(100)
            ).all()
        ]


@router.get("/analitica")
def analytics():
    with get_db_session() as db:
        return {
            "citas": {
                state: count
                for state, count in db.execute(
                    select(Cita.estado, func.count())
                    .where(Cita.clinic_id == Config.CLINIC_ID)
                    .group_by(Cita.estado)
                )
            },
            "llamadas": db.scalar(
                select(func.count())
                .select_from(Llamada)
                .where(Llamada.clinic_id == Config.CLINIC_ID)
            ),
        }
