"""Floor-plan geometry is independent of availability and reservation schemas."""
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
    fondo_ancho: float | None = Field(default=None, ge=1, le=10000, allow_inf_nan=False)
    fondo_alto: float | None = Field(default=None, ge=1, le=10000, allow_inf_nan=False)
    fondo_x: float | None = Field(default=None, ge=-10000, le=10000, allow_inf_nan=False)
    fondo_y: float | None = Field(default=None, ge=-10000, le=10000, allow_inf_nan=False)

    @model_validator(mode="after")
    def dimensiones_fondo(self):
        fields = self.model_fields_set & {"fondo_ancho", "fondo_alto"}
        if fields and (len(fields) != 2 or (self.fondo_ancho is None) != (self.fondo_alto is None)):
            raise ValueError("Indica ancho y alto del fondo juntos, o ambos null para el ajuste automático.")
        return self


class PlanoResponse(BaseModel):
    ubicacion_id: str
    version: int
    ancho: int
    alto: int
    posiciones: list[PlanoPosicion]
    tiene_fondo: bool
    fondo_ancho: float | None = None
    fondo_alto: float | None = None
    fondo_x: float = 0
    fondo_y: float = 0
