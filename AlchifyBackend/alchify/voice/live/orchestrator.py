"""Puente entre function calling de Gemini Live y el núcleo síncrono de Alchi."""

import asyncio
from collections import OrderedDict
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID
from google.genai import types

from alchify.voice.live.tools import ejecutar_herramienta_live


def _hacer_serializable(valor):
    """Convierte resultados de repositorio al contrato JSON de Gemini Live."""

    if isinstance(valor, (datetime, date, time)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, UUID):
        return str(valor)
    if isinstance(valor, dict):
        return {str(clave): _hacer_serializable(dato) for clave, dato in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_hacer_serializable(dato) for dato in valor]
    return valor

class LiveTurnOrchestrator:
    """Ejecuta las herramientas nativas de Gemini Live de forma segura."""

    def __init__(
        self,
        gestor,
        logger=None,
        max_resultados=256,
        **kwargs
    ):
        self.gestor = gestor
        self.logger = logger
        self.max_resultados = max_resultados
        
        self._resultados = OrderedDict()
        self._en_curso = {}
        self._cache_lock = asyncio.Lock()
        self._turno_lock = asyncio.Lock()

    def _procesar_sincrono(self, nombre, argumentos):
        if self.logger:
            self.logger(f"[LIVE] Ejecutando herramienta nativa: {nombre}({argumentos})")
        
        resultado = _hacer_serializable(
            ejecutar_herramienta_live(nombre, argumentos, self.gestor)
        )
        
        if self.logger:
            self.logger(f"[LIVE] Resultado herramienta {nombre}: {resultado}")
            
        return resultado

    async def _ejecutar_turno(self, nombre, argumentos):
        async with self._turno_lock:
            return await asyncio.to_thread(self._procesar_sincrono, nombre, argumentos)

    async def procesar(self, tool_call_id, nombre, argumentos):
        """Procesa una llamada exactamente una vez por identificador de Gemini."""
        if not tool_call_id:
            raise ValueError("tool_call_id no puede estar vacío")

        async with self._cache_lock:
            if tool_call_id in self._resultados:
                self._resultados.move_to_end(tool_call_id)
                return dict(self._resultados[tool_call_id])

            tarea = self._en_curso.get(tool_call_id)
            if tarea is None:
                tarea = asyncio.create_task(self._ejecutar_turno(nombre, argumentos))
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
        nombre = function_call.name
        argumentos = function_call.args or {}
        
        resultado = await self.procesar(function_call.id, nombre, argumentos)
        
        return types.FunctionResponse(
            id=function_call.id,
            name=nombre,
            response=resultado,
        )
