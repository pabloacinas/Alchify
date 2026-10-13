"""Ajustes consultables y documentos del restaurante autenticado."""

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from alchify.api.dependencies import UserContext, get_user_context, require_complete_mode
from alchify.api.errors import ERROR_RESPONSES
from alchify.config import Config
from alchify.restaurant.daily_menu import get_daily_menu, save_daily_menu
from alchify.restaurant.menu_transcription import MAX_IMAGE_BYTES, MenuTranscription, transcribe_menu
from alchify.restaurant.documents import (
    create_document, delete_document, get_document, list_documents, update_document,
)
from alchify.restaurant.settings import (
    assistant_settings, general_settings, update_general_settings, table_settings, update_table_settings,
)


router = APIRouter(tags=["Ajustes"])


class ConfirmationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    required: bool
    expected: bool


@router.get("/ajustes/confirmacion", responses=ERROR_RESPONSES)
def get_confirmation(_mode=Depends(require_complete_mode), _context=Depends(get_user_context)):
    from alchify.restaurant.confirmation import confirmation_required
    return {"required": confirmation_required()}


@router.patch("/ajustes/confirmacion", responses=ERROR_RESPONSES)
def edit_confirmation(payload: ConfirmationUpdate, _mode=Depends(require_complete_mode), context=Depends(get_user_context)):
    from alchify.restaurant.confirmation import update_confirmation
    return update_confirmation(payload.required, payload.expected, context.username or "restaurant")


class AutomationPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    max_people: int = Field(ge=0, le=1000)
    notice_enabled: bool
    notice_minutes: int = Field(ge=0, le=525600)

    @model_validator(mode="after")
    def positive_enabled_notice(self):
        if self.notice_enabled and self.notice_minutes < 1:
            raise ValueError("Indica una antelación mayor que cero.")
        return self


class AutomationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    values: AutomationPolicy
    expected: AutomationPolicy


@router.get("/ajustes/automatizacion", responses=ERROR_RESPONSES)
def get_automation(_context=Depends(get_user_context)):
    from alchify.restaurant.automation import automation_policy
    return automation_policy()


@router.patch("/ajustes/automatizacion", responses=ERROR_RESPONSES)
def edit_automation(payload: AutomationUpdate, context=Depends(get_user_context)):
    from alchify.restaurant.automation import update_automation
    return update_automation(payload.values.model_dump(), payload.expected.model_dump(), context.username or "restaurant")


class TableSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    numeracion_por_zona: bool


@router.get("/ajustes/mesas", response_model=TableSettings, responses=ERROR_RESPONSES)
def get_table_settings(_mode=Depends(require_complete_mode), _context=Depends(get_user_context)):
    return table_settings()


@router.patch("/ajustes/mesas", response_model=TableSettings, responses=ERROR_RESPONSES)
def edit_table_settings(payload: TableSettings, _mode=Depends(require_complete_mode), context=Depends(get_user_context)):
    return update_table_settings(payload.numeracion_por_zona, username=context.username or "restaurant")


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=5, max_length=84)
    content: str = Field(min_length=1, max_length=100_000)


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=100_000)
    version: str = Field(pattern=r"^[a-f0-9]{64}$")


class DocumentDelete(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = Field(pattern=r"^[a-f0-9]{64}$")


class DailyMenuUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=100_000)
    version: str | None = Field(pattern=r"^[a-f0-9]{64}$")


@router.get("/ajustes/menu-del-dia", responses=ERROR_RESPONSES)
def daily_menu(_context: UserContext = Depends(get_user_context)) -> dict | None:
    return get_daily_menu()


@router.put("/ajustes/menu-del-dia", responses=ERROR_RESPONSES)
def edit_daily_menu(payload: DailyMenuUpdate, _context: UserContext = Depends(get_user_context)) -> dict:
    return save_daily_menu(payload.content, payload.version)


@router.post("/ajustes/menu-del-dia/transcribir", response_model=MenuTranscription, responses=ERROR_RESPONSES)
async def transcribe_daily_menu(imagen: UploadFile = File(...), _context: UserContext = Depends(get_user_context)):
    try:
        raw = await imagen.read(MAX_IMAGE_BYTES + 1)
        return await transcribe_menu(raw)
    finally:
        await imagen.close()


class RestaurantSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=160)
    timezone: str = Field(min_length=1, max_length=64)
    contact_email: str = Field(min_length=3, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    reservation_duration_minutes: int = Field(ge=1, le=1440)
    max_party_size: int = Field(ge=1, le=1000)


@router.get("/ajustes", responses=ERROR_RESPONSES)
def settings(_context: UserContext = Depends(get_user_context)) -> dict:
    return {
        "restaurant": general_settings(),
        "reservation_duration_locked": False,
        "assistant": assistant_settings(),
    }


@router.put("/ajustes/restaurante", responses=ERROR_RESPONSES)
def edit_restaurant_settings(payload: RestaurantSettingsUpdate, _context: UserContext = Depends(get_user_context)) -> dict:
    return update_general_settings(payload.model_dump())


@router.get("/documentos", responses=ERROR_RESPONSES)
def documents(_context: UserContext = Depends(get_user_context)) -> list[dict]:
    return list_documents()


@router.get("/documentos/{document_id}", responses=ERROR_RESPONSES)
def document(document_id: int, _context: UserContext = Depends(get_user_context)) -> dict:
    return get_document(document_id)


@router.post("/documentos", status_code=status.HTTP_201_CREATED, responses=ERROR_RESPONSES)
def add_document(payload: DocumentCreate, _context: UserContext = Depends(get_user_context)) -> dict:
    return create_document(payload.filename, payload.content)


@router.put("/documentos/{document_id}", responses=ERROR_RESPONSES)
def edit_document(document_id: int, payload: DocumentUpdate, _context: UserContext = Depends(get_user_context)) -> dict:
    return update_document(document_id, payload.content, payload.version)


@router.delete("/documentos/{document_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERROR_RESPONSES)
def remove_document(document_id: int, payload: DocumentDelete, _context: UserContext = Depends(get_user_context)) -> Response:
    delete_document(document_id, payload.version)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
