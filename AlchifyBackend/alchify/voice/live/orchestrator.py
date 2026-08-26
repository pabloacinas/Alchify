"""Puente entre function calling de Gemini Live y el núcleo síncrono."""

import asyncio
import json
import re
import unicodedata
from collections import OrderedDict
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID
from google.genai import types

from alchify.voice.live.tools import ejecutar_herramienta_live
from alchify.reservations.validators import normalizar_ubicacion
from alchify.restaurant.runtime import get_restaurant_config


_NUMEROS_HABLADOS = {
    "cero": "0", "uno": "1", "dos": "2", "tres": "3", "cuatro": "4",
    "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9",
    "diez": "10",
}


def _normalizar_texto_ubicacion(texto):
    """Permite que ASR equipare «sala uno» con una zona llamada «Sala 1»."""
    texto = "".join(
        caracter for caracter in unicodedata.normalize("NFKD", str(texto).casefold())
        if not unicodedata.combining(caracter)
    )
    return re.sub(
        r"\b(" + "|".join(_NUMEROS_HABLADOS) + r")\b",
        lambda coincidencia: _NUMEROS_HABLADOS[coincidencia.group(1)],
        re.sub(r"\s+", " ", texto).strip(),
    )


def _es_confirmacion_afirmativa(texto):
    """Acepta confirmaciones naturales, pero no despedidas ni texto libre."""
    texto = re.sub(r"[¡!¿?.,;:]", "", str(texto).casefold()).strip()
    return bool(re.fullmatch(
        r"(?:si|sí|correcto|confirmo|vale|de acuerdo|es correcto|por favor)"
        r"(?:\s+(?:si|sí|correcto|confirmo|vale|de acuerdo|es correcto|por favor))*",
        texto,
    ))


def _es_despedida_sin_confirmacion(texto):
    """Evita ejecutar una reserva si el ASR sólo ha captado una despedida.

    La confirmación de una reserva no se clasifica aquí: la interpreta el
    modelo y la declara mediante ``datos_confirmados``. Este filtro es sólo
    una barrera mínima contra el caso conocido de «Ciao» convertido en nombre.
    """
    texto = re.sub(r"[^\w\s]", "", _normalizar_texto_ubicacion(texto)).strip()
    return bool(re.fullmatch(
        r"(?:adios|hasta luego|hasta pronto|chao|ciao|buenas)", texto
    ))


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
        self._en_curso_por_turno = {}
        # Gemini puede emitir varias function calls distintas para la misma
        # frase. El id de la call sólo protege reintentos del proveedor; esta
        # caché protege la intención normalizada dentro del turno del cliente.
        self._resultados_por_turno = OrderedDict()
        self._cache_lock = asyncio.Lock()
        self._turno_lock = asyncio.Lock()
        self._numero_turno_cliente = 0
        self._ubicacion_confirmada = None
        self._reserva_activa = False
        self._ultimo_turno_es_confirmacion = False
        self._ultimo_texto_cliente = ""
        self._confirmacion_transferencia_pendiente = False
        self._transferencia_confirmada = False

    @property
    def reserva_activa(self):
        return self._reserva_activa

    def registrar_turno_cliente(self, texto):
        """Registra el último turno final y extrae sólo elecciones explícitas.

        No se intenta convertir expresiones ambiguas como «dentro» o «fuera»
        en una zona. Los nombres y los ids proceden siempre del runtime del
        restaurante que atiende esta revisión de Cloud Run.
        """
        self._numero_turno_cliente += 1
        texto = str(texto or "")
        self._ultimo_texto_cliente = texto
        normalizado = _normalizar_texto_ubicacion(texto)
        self._ultimo_turno_es_confirmacion = _es_confirmacion_afirmativa(texto)
        if self._confirmacion_transferencia_pendiente:
            self._transferencia_confirmada = self._ultimo_turno_es_confirmacion
            self._confirmacion_transferencia_pendiente = False
        if any(palabra in normalizado for palabra in ("reserva", "reservar", "mesa")):
            self._reserva_activa = True

        for ubicacion in get_restaurant_config().locations:
            nombre_ubicacion = _normalizar_texto_ubicacion(ubicacion["nombre"])
            # Evita que una zona cuyo nombre sea parte de otra se seleccione
            # por accidente (por ejemplo, «Sala» frente a «Sala privada»).
            if re.search(r"(?<!\w)" + re.escape(nombre_ubicacion) + r"(?!\w)", normalizado):
                self._ubicacion_confirmada = ubicacion["id"]
                break

    def _argumentos_autorizados(self, nombre, argumentos):
        argumentos = dict(argumentos or {})
        if nombre not in {"comprobar_disponibilidad", "crear_reserva"}:
            return argumentos, None

        ubicacion = self._ubicacion_confirmada
        if ubicacion is None:
            if nombre == "crear_reserva":
                return argumentos, {
                    "exito": False,
                    "razon": "La zona no ha sido elegida explícitamente por el cliente.",
                    "mensaje_cliente": "Antes de confirmar la reserva, necesito que elijas una de las zonas disponibles.",
                }
            # Nunca se consulta una zona sugerida por el modelo si el cliente
            # no la ha elegido. La herramienta devolverá datos incompletos.
            argumentos["ubicacion"] = None
            return argumentos, None

        seleccion = normalizar_ubicacion(ubicacion)
        if seleccion is None:
            # Estado imposible salvo que la configuración cambie durante la
            # llamada; se trata como dato pendiente, no se adivina otra zona.
            argumentos["ubicacion"] = None
            return argumentos, None
        argumentos["ubicacion"] = seleccion["nombre"]
        if nombre == "crear_reserva" and _es_despedida_sin_confirmacion(self._ultimo_texto_cliente):
            return argumentos, {
                "exito": False,
                "razon": "El último turno del cliente es una despedida, no una confirmación de la reserva.",
                "mensaje_cliente": "Antes de confirmar la reserva, necesito que me confirmes que los datos son correctos.",
            }
        if nombre == "crear_reserva":
            etiquetas = {
                "fecha": "la fecha",
                "hora": "la hora",
                "personas": "el número de comensales",
                "nombre": "el nombre de la persona que reserva",
                "telefono": "el teléfono de contacto",
            }
            datos_faltantes = [
                etiqueta
                for campo, etiqueta in etiquetas.items()
                if argumentos.get(campo) is None
                or not str(argumentos.get(campo)).strip()
                or str(argumentos.get(campo)).strip().casefold() in {
                    "null", "none", "desconocido", "indefinido"
                }
            ]
            if datos_faltantes:
                if datos_faltantes == ["el nombre de la persona que reserva"]:
                    pregunta = "¿A nombre de quién quieres hacer la reserva?"
                elif datos_faltantes == ["el teléfono de contacto"]:
                    pregunta = "¿Cuál es el número de teléfono de contacto para la reserva?"
                else:
                    pregunta = (
                        "Antes de preparar la confirmación final, necesito "
                        + ", ".join(datos_faltantes[:-1])
                        + (" y " if len(datos_faltantes) > 1 else "")
                        + datos_faltantes[-1]
                        + "."
                    )
                return argumentos, {
                    "exito": False,
                    "estado": "datos_incompletos",
                    "datos_faltantes": datos_faltantes,
                    "pregunta_cliente": pregunta,
                    "instruccion": "Formula únicamente pregunta_cliente; no pidas todavía la confirmación final.",
                }
        if nombre == "crear_reserva" and argumentos.get("datos_confirmados") is not True:
            return argumentos, {
                "exito": False,
                "estado": "confirmacion_pendiente",
                "razon": "Aún no se ha recibido la aceptación del resumen completo.",
                "datos_reserva": {
                    campo: argumentos.get(campo)
                    for campo in ("fecha", "hora", "personas", "ubicacion", "nombre", "telefono")
                },
                "instruccion": (
                    "No pidas una confirmación genérica. Presenta ahora TODOS los datos de datos_reserva "
                    "en lenguaje natural, llama al campo telefono exclusivamente número de teléfono, "
                    "léelo dígito a dígito y termina preguntando si todo es correcto. Espera la respuesta."
                ),
            }
        return argumentos, None

    def _clave_semantica(self, nombre, argumentos):
        if nombre != "comprobar_disponibilidad":
            return None
        payload = json.dumps(argumentos, ensure_ascii=False, sort_keys=True, default=str)
        return self._numero_turno_cliente, nombre, payload

    def _solicitar_confirmacion_transferencia(self):
        self._confirmacion_transferencia_pendiente = True
        self._transferencia_confirmada = False
        return {
            "exito": True,
            "mensaje_cliente": "¿Quieres que transfiera la llamada al personal del restaurante?",
            "instruccion": "Formula únicamente mensaje_cliente y espera la respuesta del cliente.",
        }

    def _validar_transferencia(self):
        if not self._transferencia_confirmada:
            return {
                "exito": False,
                "razon": (
                    "PROHIBIDO TRANSFERIR TODAVÍA. Debes usar primero "
                    "solicitar_confirmacion_transferencia y recibir una respuesta afirmativa "
                    "del cliente en el turno siguiente."
                ),
            }
        self._transferencia_confirmada = False
        return None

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

        argumentos, rechazo = self._argumentos_autorizados(nombre, argumentos)
        if rechazo is not None:
            return rechazo
        if nombre == "solicitar_confirmacion_transferencia":
            return self._solicitar_confirmacion_transferencia()
        if nombre == "transferir_a_camarero":
            rechazo = self._validar_transferencia()
            if rechazo is not None:
                return rechazo

        clave_semantica = self._clave_semantica(nombre, argumentos)
        async with self._cache_lock:
            if tool_call_id in self._resultados:
                self._resultados.move_to_end(tool_call_id)
                return dict(self._resultados[tool_call_id])

            if clave_semantica is not None and clave_semantica in self._resultados_por_turno:
                self._resultados_por_turno.move_to_end(clave_semantica)
                resultado = dict(self._resultados_por_turno[clave_semantica])
                self._resultados[tool_call_id] = resultado
                return resultado

            tarea = self._en_curso.get(tool_call_id)
            if tarea is None:
                tarea = (
                    self._en_curso_por_turno.get(clave_semantica)
                    if clave_semantica is not None
                    else None
                )
            if tarea is None:
                tarea = asyncio.create_task(self._ejecutar_turno(nombre, argumentos))
                if clave_semantica is not None:
                    self._en_curso_por_turno[clave_semantica] = tarea
            if tool_call_id not in self._en_curso:
                self._en_curso[tool_call_id] = tarea

        try:
            resultado = await asyncio.shield(tarea)
        except Exception:
            async with self._cache_lock:
                if self._en_curso.get(tool_call_id) is tarea:
                    self._en_curso.pop(tool_call_id, None)
                if clave_semantica is not None and self._en_curso_por_turno.get(clave_semantica) is tarea:
                    self._en_curso_por_turno.pop(clave_semantica, None)
            raise

        async with self._cache_lock:
            self._en_curso.pop(tool_call_id, None)
            if clave_semantica is not None and self._en_curso_por_turno.get(clave_semantica) is tarea:
                self._en_curso_por_turno.pop(clave_semantica, None)
            self._resultados[tool_call_id] = resultado
            self._resultados.move_to_end(tool_call_id)
            if clave_semantica is not None:
                self._resultados_por_turno[clave_semantica] = dict(resultado)
                self._resultados_por_turno.move_to_end(clave_semantica)
                while len(self._resultados_por_turno) > self.max_resultados:
                    self._resultados_por_turno.popitem(last=False)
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
