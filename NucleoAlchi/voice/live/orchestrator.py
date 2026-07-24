"""Puente entre function calling de Gemini Live y el núcleo síncrono de Alchi."""

import asyncio
from collections import OrderedDict

from google.genai import types


NOMBRE_HERRAMIENTA = "procesar_turno_alchi"


def crear_herramienta_procesar_turno():
    """Declara la única herramienta que puede ejecutar lógica de negocio."""
    declaracion = types.FunctionDeclaration(
        name=NOMBRE_HERRAMIENTA,
        description=(
            "Procesa el mensaje del cliente con el sistema oficial de Alchi Burger. "
            "Debe usarse exactamente una vez en cada turno antes de responder."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "mensaje": {
                    "type": "string",
                    "description": "Transcripción literal del último turno del cliente.",
                },
            },
            "required": ["mensaje"],
            "additionalProperties": False,
        },
    )
    return types.Tool(function_declarations=[declaracion])


class LiveTurnOrchestrator:
    """Ejecuta el núcleo existente y evita repetir efectos ante tool calls duplicadas."""

    def __init__(
        self,
        cliente_texto,
        carta_md,
        horario_md,
        gestor,
        historial,
        logger=None,
        procesador_turno=None,
        max_resultados=256,
        mensajes_internos=None,
    ):
        if procesador_turno is None:
            try:
                from NucleoAlchi.main import procesar_turno
            except ImportError:
                from main import procesar_turno
            procesador_turno = procesar_turno

        self.cliente_texto = cliente_texto
        self.carta_md = carta_md
        self.horario_md = horario_md
        self.gestor = gestor
        self.historial = historial
        self.logger = logger
        self.procesador_turno = procesador_turno
        self.max_resultados = max_resultados
        self.mensajes_internos = mensajes_internos or {}
        self._resultados = OrderedDict()
        self._en_curso = {}
        self._cache_lock = asyncio.Lock()
        self._turno_lock = asyncio.Lock()

    def _procesar_sincrono(self, mensaje):
        if mensaje in self.mensajes_internos:
            return {
                "texto": self.mensajes_internos[mensaje],
                "estado": str(getattr(self.gestor, "estado", "INACTIVO")),
                "accion": "SALUDO_INICIAL",
                "flujo_reserva_activo": False,
                "finalizado": False,
            }

        chunks = self.procesador_turno(
            mensaje,
            self.cliente_texto,
            self.carta_md,
            self.horario_md,
            self.gestor,
            self.historial,
            logger=self.logger,
        )
        texto = "".join(str(chunk) for chunk in chunks)
        estado = str(getattr(self.gestor, "estado", "INACTIVO"))
        accion = getattr(self.gestor, "ultima_accion", None)
        flujo_activo = bool(self.gestor.hay_flujo_reserva_activo())
        return {
            "texto": texto,
            "estado": estado,
            "accion": accion,
            "flujo_reserva_activo": flujo_activo,
            "finalizado": not flujo_activo,
        }

    async def _ejecutar_turno(self, mensaje):
        async with self._turno_lock:
            return await asyncio.to_thread(self._procesar_sincrono, mensaje)

    async def procesar(self, tool_call_id, mensaje):
        """Procesa una llamada exactamente una vez por identificador de Gemini."""
        if not tool_call_id:
            raise ValueError("tool_call_id no puede estar vacío")
        if not isinstance(mensaje, str) or not mensaje.strip():
            raise ValueError("mensaje no puede estar vacío")

        async with self._cache_lock:
            if tool_call_id in self._resultados:
                self._resultados.move_to_end(tool_call_id)
                return dict(self._resultados[tool_call_id])

            tarea = self._en_curso.get(tool_call_id)
            if tarea is None:
                tarea = asyncio.create_task(self._ejecutar_turno(mensaje.strip()))
                self._en_curso[tool_call_id] = tarea

        try:
            resultado = await asyncio.shield(tarea)
        except Exception:
            async with self._cache_lock:
                if self._en_curso.get(tool_call_id) is tarea:
                    self._en_curso.pop(tool_call_id, None)
            raise

        async with self._cache_lock:
            self._en_curso.pop(tool_call_id, None)
            self._resultados[tool_call_id] = resultado
            self._resultados.move_to_end(tool_call_id)
            while len(self._resultados) > self.max_resultados:
                self._resultados.popitem(last=False)

        return dict(resultado)

    async def procesar_function_call(self, function_call):
        """Convierte una FunctionCall del SDK en su FunctionResponse correlacionada."""
        if function_call.name != NOMBRE_HERRAMIENTA:
            raise ValueError(f"Herramienta Live no soportada: {function_call.name}")

        argumentos = function_call.args or {}
        resultado = await self.procesar(function_call.id, argumentos.get("mensaje"))
        return types.FunctionResponse(
            id=function_call.id,
            name=NOMBRE_HERRAMIENTA,
            response=resultado,
        )