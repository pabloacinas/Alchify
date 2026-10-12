"""Floor-plan geometry is independent of availability and reservation schemas."""
from pydantic import BaseModel, ConfigDict, Field, field_validator


class PlanoSilla(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: int = Field(ge=1)
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)


class PlanoPosicion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pk: int = Field(ge=1)
    x: float = Field(ge=0, allow_inf_nan=False)
    y: float = Field(ge=0, allow_inf_nan=False)
    rotacion: float | None = Field(default=None, allow_inf_nan=False)
    sillas: list[PlanoSilla] | None = None

    @field_validator("rotacion")
    @classmethod
    def normalizar_rotacion(cls, value):
        return value % 360 if value is not None else None


class PlanoGuardar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)
    ancho: int = Field(ge=400, le=10000)
    alto: int = Field(ge=400, le=10000)
    posiciones: list[PlanoPosicion] = Field(max_length=1000)
    quitar_fondo: bool = False


class PlanoResponse(BaseModel):
    ubicacion_id: str
    version: int
    ancho: int
    alto: int
    posiciones: list[PlanoPosicion]
    tiene_fondo: bool
