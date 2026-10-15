import asyncio
import io
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.genai import types
from google.auth.credentials import AnonymousCredentials
from PIL import Image

from alchify.api.dependencies import UserContext, get_user_context
from alchify.api.errors import authentication_error_handler, domain_error_handler
from alchify.api.routers import settings
from alchify.auth.service import AuthenticationError
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant import menu_transcription as transcription


def picture(kind="JPEG", size=(200, 100)):
    stream = io.BytesIO()
    Image.new("RGB", size, "white").save(stream, format=kind)
    return stream.getvalue()


def response(content="## Primeros\n- Fabada\n\nPrecio: 18 €", warnings=None, finish=types.FinishReason.STOP):
    return SimpleNamespace(candidates=[SimpleNamespace(finish_reason=finish)],
                           text=json.dumps({"content": content, "warnings": warnings or []}))


@pytest.mark.parametrize("kind,mime", [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")])
def test_validates_bytes_not_the_filename(kind, mime):
    assert transcription.validate_image(picture(kind)) == mime


@pytest.mark.parametrize("raw", [b"", b"not a photo", b"x" * (5 * 1024 * 1024 + 1),
                                  picture("GIF"), picture(size=(8193, 1)), picture()[:-20]],
                         ids=["empty", "not-image", "too-large", "unsupported", "too-wide", "truncated"])
def test_invalid_images_never_reach_vertex(raw, monkeypatch):
    generate = AsyncMock()
    monkeypatch.setattr(transcription, "_generate", generate)
    with pytest.raises(ReservationDomainError) as error:
        asyncio.run(transcription.transcribe_menu(raw))
    assert error.value.code == "menu_imagen_invalida"
    generate.assert_not_called()


def test_rejects_animated_webp():
    stream = io.BytesIO()
    first = Image.new("RGB", (10, 10), "red")
    first.save(stream, format="WEBP", save_all=True, append_images=[Image.new("RGB", (10, 10), "blue")])
    with pytest.raises(ReservationDomainError):
        transcription.validate_image(stream.getvalue())


def test_transcribes_without_logging_text(monkeypatch, caplog):
    generate = AsyncMock(return_value=response())
    monkeypatch.setattr(transcription, "_generate", generate)
    with caplog.at_level("INFO", logger=transcription.__name__):
        result = asyncio.run(transcription.transcribe_menu(picture()))
    assert "Fabada" in result.content
    assert generate.await_count == 1
    assert "duration_ms=" in caplog.text and "outcome=success" in caplog.text
    assert "Fabada" not in caplog.text and "18 €" not in caplog.text


def test_ilegible_always_has_a_warning(monkeypatch):
    monkeypatch.setattr(transcription, "_generate", AsyncMock(return_value=response("- [ilegible]")))
    result = asyncio.run(transcription.transcribe_menu(picture()))
    assert result.warnings


@pytest.mark.parametrize("reply,code", [
    (response(""), "menu_no_reconocible"),
    (response("   "), "menu_no_reconocible"),
    (response(finish=types.FinishReason.MAX_TOKENS), "menu_transcripcion_invalida"),
    (response(finish=types.FinishReason.SAFETY), "menu_transcripcion_invalida"),
    (SimpleNamespace(candidates=[], text=None), "menu_transcripcion_invalida"),
    (SimpleNamespace(candidates=[SimpleNamespace(finish_reason=types.FinishReason.STOP)], text="not json"), "menu_transcripcion_invalida"),
])
def test_empty_blocked_or_truncated_output_is_not_applied(reply, code, monkeypatch):
    monkeypatch.setattr(transcription, "_generate", AsyncMock(return_value=reply))
    with pytest.raises(ReservationDomainError) as error:
        asyncio.run(transcription.transcribe_menu(picture()))
    assert error.value.code == code


@pytest.mark.parametrize("failure", [TimeoutError(), RuntimeError("provider secret")])
def test_provider_failure_is_safe_and_not_retried(failure, monkeypatch, caplog):
    generate = AsyncMock(side_effect=failure)
    monkeypatch.setattr(transcription, "_generate", generate)
    with pytest.raises(ReservationDomainError) as error:
        asyncio.run(transcription.transcribe_menu(picture()))
    assert error.value.code == "menu_transcripcion_no_disponible"
    assert "provider secret" not in error.value.message + caplog.text
    assert generate.await_count == 1


def test_deadline_cancels_generation(monkeypatch):
    cancelled = []

    async def slow(*args):
        try:
            await asyncio.sleep(1)
        finally:
            cancelled.append(True)

    monkeypatch.setattr(transcription, "_generate", slow)
    monkeypatch.setattr(transcription, "TIMEOUT_SECONDS", 0.01)
    with pytest.raises(ReservationDomainError) as error:
        asyncio.run(transcription.transcribe_menu(picture()))
    assert error.value.code == "menu_transcripcion_no_disponible"
    assert cancelled == [True]


def test_sdk_uses_vertex_menu_configuration_and_one_attempt(monkeypatch):
    generate = AsyncMock(return_value=response())
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate))
    context = AsyncMock()
    context.__aenter__.return_value = client
    factory_args = []

    def factory(**kwargs):
        factory_args.append(kwargs)
        return SimpleNamespace(aio=context)

    monkeypatch.setattr(transcription.genai, "Client", factory)
    asyncio.run(transcription._generate(picture(), "image/jpeg"))
    options = factory_args[0]
    assert options["vertexai"] is True
    assert options["location"] == transcription.Config.GEMINI_MENU_LOCATION
    assert options["http_options"].timeout == 30_000
    assert options["http_options"].retry_options.attempts == 1
    assert generate.call_args.kwargs["model"] == transcription.Config.GEMINI_MENU_MODEL
    assert generate.call_args.kwargs["config"].tools is None
    context.__aexit__.assert_awaited_once()


def test_real_sdk_serializes_multimodal_vertex_request_without_network(monkeypatch):
    real_client = transcription.genai.Client
    requests = []

    def transport(request):
        requests.append(request)
        return httpx.Response(200, json={"candidates": [{
            "content": {"role": "model", "parts": [{"text": json.dumps({"content": "- Fabada", "warnings": []})}]},
            "finishReason": "STOP",
        }]})

    def factory(**kwargs):
        kwargs["project"] = "menu-test-project"
        credentials = AnonymousCredentials()
        credentials.token = "menu-test-token"
        kwargs["credentials"] = credentials
        kwargs["http_options"].httpx_async_client = httpx.AsyncClient(transport=httpx.MockTransport(transport))
        return real_client(**kwargs)

    monkeypatch.setattr(transcription.genai, "Client", factory)
    reply = asyncio.run(transcription._generate(picture(), "image/jpeg"))
    assert "Fabada" in reply.text
    assert len(requests) == 1
    assert "/projects/menu-test-project/locations/" in requests[0].url.path
    body = json.loads(requests[0].content)
    inline_data = body["contents"][0]["parts"][0]["inlineData"]
    assert inline_data.get("mimeType", inline_data.get("mime_type")) == "image/jpeg"
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    thinking = body["generationConfig"]["thinkingConfig"]
    assert thinking.get("thinkingLevel", thinking.get("thinking_level")) == "MINIMAL"
    assert "tools" not in body


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(settings.router, prefix="/api/v1")
    app.add_exception_handler(ReservationDomainError, domain_error_handler)
    app.add_exception_handler(AuthenticationError, authentication_error_handler)
    return TestClient(app)


def test_menu_endpoints_require_authentication(client, monkeypatch):
    generate = AsyncMock()
    monkeypatch.setattr(settings, "transcribe_menu", generate)
    path = "/api/v1/ajustes/menu-del-dia"
    assert client.get(path).status_code == 401
    assert client.put(path, json={"content": "Fabada", "version": None}).status_code == 401
    assert client.post(path + "/transcribir", files={"imagen": ("foto.jpg", picture())}).status_code == 401
    generate.assert_not_called()


def test_transcription_api_does_not_publish_or_store_photo(client, monkeypatch, tmp_path):
    client.app.dependency_overrides[get_user_context] = lambda: UserContext()
    monkeypatch.setattr(transcription, "_generate", AsyncMock(return_value=response()))
    monkeypatch.setattr(transcription.Config, "RESTAURANT_ASSETS_DIR", str(tmp_path))
    save = AsyncMock()
    monkeypatch.setattr(settings, "save_daily_menu", save)
    result = client.post("/api/v1/ajustes/menu-del-dia/transcribir", files={"imagen": ("fake.txt", picture(), "text/plain")})
    assert result.status_code == 200
    assert "Fabada" in result.json()["content"]
    assert list(tmp_path.rglob("*")) == []
    save.assert_not_called()
    invalid = client.post("/api/v1/ajustes/menu-del-dia/transcribir", files={"imagen": ("foto.jpg", b"fake")})
    assert invalid.status_code == 400
    assert invalid.json()["code"] == "menu_imagen_invalida"


def test_menu_write_requires_explicit_version_and_rejects_tenant(client):
    client.app.dependency_overrides[get_user_context] = lambda: UserContext()
    path = "/api/v1/ajustes/menu-del-dia"
    assert client.put(path, json={"content": "Fabada"}).status_code == 422
    assert client.put(path, json={"content": "Fabada", "version": None, "restaurant_id": "other"}).status_code == 422
