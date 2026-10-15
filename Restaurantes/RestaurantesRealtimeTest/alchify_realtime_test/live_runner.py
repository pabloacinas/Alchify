from __future__ import annotations

import asyncio
from typing import Any

from google.genai import types

from .models import ToolEvent


class _UnusedWebSocket:
    """Marcador explícito: el simulador no abre ni emula una conexión Twilio."""


class LiveConversation:
    def __init__(self, logger=print, phone: str = "600123123"):
        from alchify.core.context import cargar_contexto_restaurante
        from alchify.llm.client import obtener_cliente
        from alchify.telephony.live import ControladorTelefoniaLive

        carta_md, horario_md = cargar_contexto_restaurante()
        self.controller = ControladorTelefoniaLive(
            ws=_UnusedWebSocket(),
            stream_sid="realtime-test",
            telefono=phone,
            cliente_texto=obtener_cliente(),
            carta_md=carta_md,
            horario_md=horario_md,
            logger=logger,
        )
        self.live = self.controller.live
        self.orchestrator = self.controller.orchestrator
        self._context = None
        self._session = None
        self.last_audio_bytes = b""

    async def __aenter__(self):
        self._context = self.live.conectar()
        self._session = await self._context.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        if self._context is not None:
            return await self._context.__aexit__(exc_type, exc, traceback)
        return False

    async def send_turn(self, text: str, timeout: float = 30.0) -> tuple[str, list[ToolEvent]]:
        if self._session is None:
            raise RuntimeError("La sesión Live no está conectada.")
        self.orchestrator.registrar_turno_cliente(text)
        if self.orchestrator.debe_retener_audio_proximo_turno():
            self.live.retener_siguiente_respuesta_para_herramienta()
        # ``send_realtime_input`` está reservado por el SDK para audio y vídeo
        # sujetos a VAD. Para texto conversacional y tool calling usamos un
        # turno de cliente explícitamente cerrado; así la respuesta posterior
        # a ``send_tool_response`` conserva su orden y llega completa.
        await self._session.send_client_content(
            turns=types.Content(role="user", parts=[types.Part(text=text)]),
            turn_complete=True,
        )
        return await asyncio.wait_for(self._receive_turn(), timeout=timeout)

    async def _receive_turn(self) -> tuple[str, list[ToolEvent]]:
        fragments: list[str] = []
        audio_chunks: list[bytes] = []
        tools: list[ToolEvent] = []
        turn_complete = False
        empty_receives = 0

        def on_output(text: str, finished: bool) -> None:
            if text:
                fragments.append(text)

        def on_audio(pcm_bytes: bytes) -> None:
            if pcm_bytes:
                audio_chunks.append(pcm_bytes)

        def on_tool(call, response) -> None:
            arguments = dict(call.args or {})
            value: Any = getattr(response, "response", response)
            tools.append(ToolEvent(name=call.name, arguments=arguments, response=value))

        def on_complete() -> None:
            nonlocal turn_complete
            turn_complete = True

        # El SDK termina el iterador tras entregar un function call. La
        # respuesta verbal del modelo llega en un iterador posterior, después
        # de send_tool_response; hay que seguir llamando a receive() hasta que
        # el servidor marque explícitamente el fin del turno.
        while not turn_complete:
            received_message = False
            async for message in self._session.receive():
                received_message = True
                has_tool_call = bool(
                    getattr(message, "tool_call", None)
                    and getattr(message.tool_call, "function_calls", None)
                )
                await self.live.procesar_mensaje(
                    self._session,
                    message,
                    on_audio=on_audio,
                    on_output_transcription=on_output,
                    on_tool_response=on_tool,
                    on_turn_complete=on_complete,
                )
                # Live puede incluir turn_complete en el mismo paquete que
                # solicita una herramienta. Ese marcador solo cierra el tramo
                # previo a send_tool_response, no el turno conversacional.
                if has_tool_call:
                    turn_complete = False
                    # En telefonía real el flujo de audio emite el final de
                    # actividad. Con entrada textual no existe ese cierre de
                    # micro, por lo que lo señalamos sin añadir contenido de
                    # usuario para que Live continúe tras la tool response.
                    await self._session.send_realtime_input(audio_stream_end=True)
                if turn_complete:
                    break
            if not received_message:
                # Después de una respuesta de herramienta el socket puede
                # devolver temporalmente un iterador vacío mientras Gemini
                # procesa ``send_tool_response``. Reintentamos dentro del
                # timeout del turno sin inyectar una frase adicional.
                empty_receives += 1
                if empty_receives >= 100:
                    break
                await asyncio.sleep(0.1)
            else:
                empty_receives = 0
        answer = "".join(fragments).strip()
        self.last_audio_bytes = b"".join(audio_chunks)
        if answer:
            self.orchestrator.registrar_turno_asistente(answer)
        return answer, tools
