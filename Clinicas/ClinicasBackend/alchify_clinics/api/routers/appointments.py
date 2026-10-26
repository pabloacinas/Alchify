from uuid import uuid4
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from alchify_clinics.api.dependencies import get_user_context
from alchify_clinics.appointments.service import ServicioCitasReal

router = APIRouter(
    prefix="/citas", dependencies=[Depends(get_user_context)], tags=["Citas"]
)


class Create(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str = Field(min_length=1, max_length=160)
    telefono: str
    fecha: str
    hora: str


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fecha: str
    hora: str
    version: int = Field(ge=1)


class Version(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)


@router.get("")
def list_citas():
    return ServicioCitasReal().list()


@router.get("/{id}")
def detail(id: int):
    row = next((r for r in ServicioCitasReal().list() if r["id"] == id), None)
    if row is None:
        raise HTTPException(404, "Cita no encontrada")
    return row


@router.post("", status_code=201)
def create(
    data: Create,
    context=Depends(get_user_context),
    idempotency_key: str = Header(
        alias="Idempotency-Key", min_length=1, max_length=120
    ),
):
    return ServicioCitasReal(actor=context.username).mutate(
        "crear", data.model_dump(), operation_key="api:" + idempotency_key
    )


@router.patch("/{id}")
def change(
    id: int,
    data: Change,
    context=Depends(get_user_context),
    idempotency_key: str = Header(alias="Idempotency-Key", max_length=120),
):
    return ServicioCitasReal(actor=context.username).mutate(
        "modificar",
        {"id": id, **data.model_dump()},
        operation_key="api:" + idempotency_key,
    )


@router.post("/{id}/cancelacion")
def cancel(
    id: int,
    data: Version,
    context=Depends(get_user_context),
    idempotency_key: str = Header(alias="Idempotency-Key", max_length=120),
):
    return ServicioCitasReal(actor=context.username).mutate(
        "cancelar",
        {"id": id, **data.model_dump()},
        operation_key="api:" + idempotency_key,
    )


@router.post("/{id}/aceptacion")
def accept(
    id: int,
    data: Version,
    context=Depends(get_user_context),
    idempotency_key: str = Header(alias="Idempotency-Key", max_length=120),
):
    from alchify_clinics.clinic.runtime import get_clinic_config
    from datetime import datetime
    from zoneinfo import ZoneInfo

    current = detail(id)
    local = datetime.fromisoformat(current["inicio"]).astimezone(
        ZoneInfo(get_clinic_config().timezone)
    )
    return ServicioCitasReal(actor=context.username).mutate(
        "aceptar",
        {
            "id": id,
            "version": data.version,
            "fecha": local.date().isoformat(),
            "hora": local.strftime("%H:%M"),
        },
        operation_key="api:" + idempotency_key,
    )


@router.post("/{id}/rechazo")
def reject(
    id: int,
    data: Version,
    context=Depends(get_user_context),
    idempotency_key: str = Header(alias="Idempotency-Key", max_length=120),
):
    return ServicioCitasReal(actor=context.username).mutate(
        "rechazar",
        {"id": id, **data.model_dump()},
        operation_key="api:" + idempotency_key,
    )
