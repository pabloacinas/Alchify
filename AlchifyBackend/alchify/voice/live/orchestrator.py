"""Puente entre function calling de Gemini Live y el núcleo síncrono."""

import asyncio
import json
import re
import secrets
from collections import OrderedDict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID
from google.genai import types

from alchify.voice.live.tools import (
    ejecutar_herramienta_live,
    validar_fecha_disponibilidad,
)
from alchify.assistant_policy import bloqueo_antelacion_para_voz, bloqueo_grupo_grande, grupo_supera_limite_asistente
from alchify.config import Config
from alchify.reservations.observations import UNSET, normalize_observations
from alchify.reservations.providers.contract import ProviderError
from alchify.voice.live.evidence import (
    mentioned_hours as _menciones_horarias,
    normalize_intent_text as _normalizar_texto_intencion,
)
from alchify.voice.live.tooling import (
    CONFIRMATION_OPERATIONS,
    CONFIRMATION_TOOLS,
    LiveToolName,
    RESERVATION_FLOW_TOOLS,
)
from alchify.restaurant.runtime import get_restaurant_config
from alchify.reservations.validators import (
    normalizar_ubicacion,
    validar_nombre_titular,
    validar_fecha_hora_live,
    validar_personas,
)


_DIGITOS_HABLADOS = {
    "0": "cero", "1": "uno", "2": "dos", "3": "tres", "4": "cuatro",
    "5": "cinco", "6": "seis", "7": "siete", "8": "ocho", "9": "nueve",
}

_NUMEROS_PARA_VOZ = {
    0: "cero", 1: "una", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco",
    6: "seis", 7: "siete", 8: "ocho", 9: "nueve", 10: "diez",
    11: "once", 12: "doce", 13: "trece", 14: "catorce", 15: "quince",
    16: "dieciséis", 17: "diecisiete", 18: "dieciocho", 19: "diecinueve",
    20: "veinte", 21: "veintiuna", 22: "veintidós", 23: "veintitrés",
    24: "veinticuatro", 25: "veinticinco", 26: "veintiséis", 27: "veintisiete",
    28: "veintiocho", 29: "veintinueve", 30: "treinta", 31: "treinta y una",
    32: "treinta y dos", 33: "treinta y tres", 34: "treinta y cuatro",
    35: "treinta y cinco", 36: "treinta y seis", 37: "treinta y siete",
    38: "treinta y ocho", 39: "treinta y nueve", 40: "cuarenta",
    41: "cuarenta y una", 42: "cuarenta y dos", 43: "cuarenta y tres",
    44: "cuarenta y cuatro", 45: "cuarenta y cinco", 46: "cuarenta y seis",
    47: "cuarenta y siete", 48: "cuarenta y ocho", 49: "cuarenta y nueve",
    50: "cincuenta", 51: "cincuenta y una", 52: "cincuenta y dos",
    53: "cincuenta y tres", 54: "cincuenta y cuatro", 55: "cincuenta y cinco",
    56: "cincuenta y seis", 57: "cincuenta y siete", 58: "cincuenta y ocho",
    59: "cincuenta y nueve",
}

_NUMEROS_COMENSALES = {
    palabra: numero for numero, palabra in _NUMEROS_PARA_VOZ.items() if numero > 0
}
_NUMEROS_COMENSALES.update({
    "un": 1, "uno": 1, "dieciseis": 16, "veintiuno": 21,
    "treinta y uno": 31, "cuarenta y uno": 41, "cincuenta y uno": 51,
})

_PATRON_NUMERO_COMENSALES = r"\d{1,3}|" + "|".join(
    re.escape(palabra)
    for palabra in sorted(_NUMEROS_COMENSALES, key=len, reverse=True)
)


def _numero_comensales_texto(valor):
    texto = str(valor or "").strip().casefold()
    if texto.isdigit():
        return int(texto)
    return _NUMEROS_COMENSALES.get(texto)


def _extraer_comensales_explicitos(texto, *, respuesta_a_pregunta=False):
    """Extrae solo cantidades que el cliente vincula a los comensales."""
    frase = str(texto or "").strip()
    patrones = (
        rf"\b({_PATRON_NUMERO_COMENSALES})\s*(?:personas?|comensales?)\b",
        rf"\b(?:somos|seremos|ser[ií]amos|iremos|vamos(?:\s+a\s+ser)?)\s+({_PATRON_NUMERO_COMENSALES})\b",
        rf"\b(?:mesa|reserva(?:r)?)\s+para\s+({_PATRON_NUMERO_COMENSALES})\b",
    )
    for patron in patrones:
        coincidencia = re.search(patron, frase, re.IGNORECASE)
        if coincidencia:
            return _numero_comensales_texto(coincidencia.group(1))
    if re.search(r"\b(?:yo\s+solo|solo\s+yo|para\s+m[ií]\s+solo)\b", frase, re.IGNORECASE):
        return 1
    if respuesta_a_pregunta:
        coincidencia = re.match(
            rf"\s*(?:(?:pues|bueno|vale|mira|eh)\s*[,;:]?\s*)*(?:para\s+)?({_PATRON_NUMERO_COMENSALES})\b",
            frase,
            re.IGNORECASE,
        )
        if coincidencia:
            return _numero_comensales_texto(coincidencia.group(1))
    return None


def _pregunta_por_comensales(texto):
    return bool(re.search(
        r"(?:cu[aá]ntas?\s+personas|cu[aá]ntos?\s+comensales|"
        r"n[uú]mero\s+de\s+(?:personas|comensales)|para\s+cu[aá]ntos?)",
        str(texto or ""),
        re.IGNORECASE,
    ))


def _afirmacion_breve(texto):
    normalizado = re.sub(r"[^a-záéíóúüñ]+", " ", str(texto or "").casefold()).strip()
    return normalizado in {
        "si", "sí", "correcto", "correcta", "exacto", "exactamente",
        "si correcto", "sí correcto", "si es correcto", "sí es correcto",
        "de acuerdo", "vale",
    }


def _autoriza_consulta_hora_actual(texto, *, flujo_reserva_activo=False):
    """Exige evidencia textual antes de permitir la herramienta temporal."""

    normalizado = _normalizar_texto_intencion(texto)
    pregunta_temporal = any(re.search(patron, normalizado) for patron in (
        r"\bque hora (?:es|son|tenemos)\b",
        r"\b(?:dime|me dices|puedes decirme) la hora\b",
        r"\bhora actual\b",
        r"\bque (?:dia|fecha) (?:es|tenemos)\b",
        r"\ben que (?:dia|fecha) estamos\b",
        r"\ba cuanto estamos\b",
        r"\b(?:esta|sigue) (?:abierto|cerrado) ahora\b",
    ))
    if pregunta_temporal:
        return True

    referencia_relativa = bool(re.search(
        r"\b(?:hoy|manana|pasado manana|esta manana|esta tarde|esta noche)\b",
        normalizado,
    ))
    intencion_reserva = flujo_reserva_activo or bool(re.search(
        r"\b(?:reservar|reserva|mesa|modificar|cancelar)\b",
        normalizado,
    ))
    return referencia_relativa and intencion_reserva


def _telefono_para_voz(telefono):
    digitos = re.sub(r"\D", "", str(telefono or ""))
    if digitos.startswith("34") and len(digitos) == 11:
        digitos = digitos[2:]
    grupos = [digitos[indice:indice + 3] for indice in range(0, len(digitos), 3)]
    return " — ".join(", ".join(_DIGITOS_HABLADOS[d] for d in grupo) for grupo in grupos)


def _hora_para_voz(hora):
    """Convierte HH:MM a una expresión española que nunca expone 24 horas."""
    try:
        horas, minutos = (int(parte) for parte in str(hora).split(":", 1))
        if not 0 <= horas <= 23 or not 0 <= minutos <= 59:
            raise ValueError
    except (TypeError, ValueError):
        return str(hora or "")
    if horas == 0 and minutos == 0:
        return "medianoche"
    if horas == 12 and minutos == 0:
        return "las doce del mediodía"
    hora_12 = horas % 12 or 12
    articulo = "la" if hora_12 == 1 else "las"
    if minutos == 0:
        minutos_voz = ""
    elif minutos == 15:
        minutos_voz = " y cuarto"
    elif minutos == 30:
        minutos_voz = " y media"
    else:
        minutos_hablados = {
            21: "veintiuno", 31: "treinta y uno", 41: "cuarenta y uno", 51: "cincuenta y uno",
        }.get(minutos, _NUMEROS_PARA_VOZ[minutos])
        minutos_voz = f" y {minutos_hablados}"
    franja = "de la madrugada" if horas < 6 else "de la tarde" if 13 <= horas < 20 else "de la noche" if horas >= 20 else "de la mañana"
    return f"{articulo} {_NUMEROS_PARA_VOZ[hora_12]}{minutos_voz} {franja}"


def _es_hora_tecnica(valor):
    return bool(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(valor or "")))


def _anotar_horas_para_voz(valor, *, hora_solicitada=None):
    """Añade equivalentes hablados sin alterar los datos técnicos internos."""
    if isinstance(valor, list):
        return [_anotar_horas_para_voz(item) for item in valor]
    if not isinstance(valor, dict):
        return valor

    resultado = {
        clave: _anotar_horas_para_voz(dato)
        for clave, dato in valor.items()
    }
    hora = resultado.get("hora") or resultado.get("hora_local")
    if _es_hora_tecnica(hora):
        resultado["hora_para_voz"] = _hora_para_voz(hora)

    alternativas = resultado.get("alternativas")
    if isinstance(alternativas, list):
        resultado["alternativas_para_voz"] = [
            _hora_para_voz(item) if _es_hora_tecnica(item) else (
                item.get("hora_para_voz", item) if isinstance(item, dict) else item
            )
            for item in alternativas
        ]

    if _es_hora_tecnica(hora_solicitada):
        resultado.setdefault("hora_para_voz", _hora_para_voz(hora_solicitada))
    return resultado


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
        telefono_llamante=None,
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
        self._turno_disponibilidad_consultado = None
        self._ultimo_texto_cliente = ""
        self._ultimo_texto_asistente = ""
        self._personas_confirmadas_cliente = None
        self._hora_cliente_ambigua = False
        self._horas_candidatas_ambiguas = set()
        self._turno_solicitud_aclaracion_hora = None
        self._meridiem_cliente = None
        self._ubicacion_confirmada_cliente = None
        self._ubicacion_cliente_ambigua = False
        self._confirmacion_transferencia_pendiente = False
        self._turno_solicitud_transferencia = None
        self._flujo_reserva_activo = False
        self._propuestas = {}
        self._propuesta_pendiente_id = None
        self._modificacion_por_antelacion = None
        self._observaciones_borrador = UNSET
        self._reserva_observaciones_id = None
        self._reserva_observaciones_version = None
        telefono = re.sub(r"\D", "", str(telefono_llamante or ""))
        if telefono.startswith("34") and len(telefono) == 11:
            telefono = telefono[2:]
        self._telefono_llamante = telefono if len(telefono) == 9 else None
        self._telefono_contacto = self._telefono_llamante
        self._telefono_origen = "llamante" if self._telefono_llamante else None

    def actualizar_telefono_llamante(self, telefono_llamante):
        """Reconciliación tardía para sesiones precalentadas antes de /media."""
        telefono = re.sub(r"\D", "", str(telefono_llamante or ""))
        if telefono.startswith("34") and len(telefono) == 11:
            telefono = telefono[2:]
        if len(telefono) != 9:
            return
        self._telefono_llamante = telefono
        if self._telefono_origen in {None, "llamante"}:
            self._telefono_contacto = telefono
            self._telefono_origen = "llamante"

    @property
    def reserva_activa(self):
        return self._flujo_reserva_activo

    @property
    def flujo_reserva_activo(self):
        return self._flujo_reserva_activo

    def debe_retener_audio_proximo_turno(self):
        """Retiene audio de reserva hasta conocer el resultado estructurado.

        Si el modelo intenta confirmar pese a que la respuesta sea ambigua, el
        audio previo a la herramienta tampoco debe llegar al cliente.
        """
        propuesta_pendiente = self._propuestas.get(self._propuesta_pendiente_id)
        if propuesta_pendiente and propuesta_pendiente["estado"] == "pendiente":
            return True
        if self._flujo_reserva_activo:
            return True
        return bool(re.search(
            r"\b(?:reserv(?:a|ar)|mesa|disponibilidad|cancelar|modificar\s+reserva)\b",
            self._ultimo_texto_cliente,
            re.IGNORECASE,
        ))

    def registrar_turno_cliente(self, texto):
        """Registra el turno y conserva evidencia de comensales, hora y zona."""
        self._numero_turno_cliente += 1
        self._ultimo_texto_cliente = str(texto or "")
        personas = _extraer_comensales_explicitos(
            self._ultimo_texto_cliente,
            respuesta_a_pregunta=_pregunta_por_comensales(self._ultimo_texto_asistente),
        )
        if personas is None and _afirmacion_breve(self._ultimo_texto_cliente):
            personas = _extraer_comensales_explicitos(self._ultimo_texto_asistente)
        if personas is not None:
            self._personas_confirmadas_cliente = personas
        texto_meridiem = _normalizar_texto_intencion(self._ultimo_texto_cliente)
        if re.search(r"\b(?:de|por) la noche\b|\bpor la tarde\b", texto_meridiem):
            self._meridiem_cliente = "pm"
        elif re.search(r"\b(?:de|por) la manana\b", texto_meridiem):
            self._meridiem_cliente = "am"
        texto_evidencia = self._ultimo_texto_cliente
        if _afirmacion_breve(texto_evidencia):
            texto_evidencia = self._ultimo_texto_asistente
        horas = _menciones_horarias(texto_evidencia)
        if horas:
            self._hora_cliente_ambigua = len(horas) > 1
            self._horas_candidatas_ambiguas.clear()
            self._turno_solicitud_aclaracion_hora = None
        texto_normalizado = _normalizar_texto_intencion(texto_evidencia)
        ubicaciones_mencionadas = []
        for ubicacion in get_restaurant_config().locations:
            nombre = _normalizar_texto_intencion(ubicacion["nombre"])
            if re.search(rf"\b{re.escape(nombre)}\b", texto_normalizado):
                ubicaciones_mencionadas.append(ubicacion["id"])
        if ubicaciones_mencionadas:
            self._ubicacion_cliente_ambigua = len(ubicaciones_mencionadas) > 1
            self._ubicacion_confirmada_cliente = (
                ubicaciones_mencionadas[0]
                if len(ubicaciones_mencionadas) == 1
                else None
            )

    def _ajustar_hora_por_meridiem(self, argumentos):
        """Convierte una hora de 12 h solo tras aclaración explícita del cliente."""
        if self._meridiem_cliente not in {"am", "pm"}:
            return dict(argumentos)
        ajustados = dict(argumentos)
        coincidencia = re.fullmatch(r"(0?\d|1[0-2]):([0-5]\d)", str(ajustados.get("hora") or ""))
        if not coincidencia:
            return ajustados
        horas, minutos = (int(valor) for valor in coincidencia.groups())
        if self._meridiem_cliente == "pm" and horas < 12:
            horas += 12
        elif self._meridiem_cliente == "am" and horas == 12:
            horas = 0
        ajustados["hora"] = f"{horas:02d}:{minutos:02d}"
        return ajustados

    def registrar_turno_asistente(self, texto):
        """Marca que el modelo terminó una locución posterior a la propuesta."""
        self._ultimo_texto_asistente = str(texto or "")
        if not self._propuesta_pendiente_id:
            return
        propuesta = self._propuestas.get(self._propuesta_pendiente_id)
        if propuesta and propuesta["estado"] == "pendiente":
            propuesta["presentada"] = True
            propuesta["turno_presentado"] = self._numero_turno_cliente
            self._log_estado("propuesta_presentada", propuesta)

    def _log_estado(self, evento, propuesta=None, **extra):
        if not self.logger:
            return
        datos = {"evento": evento, **extra}
        if propuesta:
            datos.update({
                "proposal_id": propuesta["id"][-6:],
                "operacion": propuesta["operacion"],
                "estado": propuesta["estado"],
            })
        self.logger(f"[LIVE][RESERVA] {json.dumps(datos, ensure_ascii=False, sort_keys=True)}")

    def _reservations(self):
        """Devuelve exclusivamente la fachada de reservas del contexto Live."""
        return getattr(self.gestor, "servicio", self.gestor)

    @staticmethod
    def _provider_location(value):
        if not value:
            return None
        if Config.ALCHIFY_MODE == "integrated":
            opaque = str(value).strip()
            return {"id": opaque, "nombre": opaque} if opaque else None
        return normalizar_ubicacion(value)

    @staticmethod
    def _limpiar_resultado(resultado):
        if not isinstance(resultado, dict):
            return resultado
        return {
            clave: valor for clave, valor in resultado.items()
            if clave not in {"instruccion", "mensaje"}
        }

    def _normalizar_datos(self, args, *, base=None):
        args = self._ajustar_hora_por_meridiem(args)
        datos = dict(base or {})
        if Config.ALCHIFY_MODE == "complete":
            if self._observaciones_borrador is not UNSET:
                datos["observaciones"] = self._observaciones_borrador
            if "observaciones" in args:
                datos["observaciones"] = normalize_observations(args["observaciones"])
                self._observaciones_borrador = datos["observaciones"]
        for campo in ("fecha", "hora", "personas", "ubicacion", "nombre", "telefono"):
            if args.get(campo) is not None and str(args.get(campo)).strip():
                datos[campo] = args.get(campo)
        ubicacion = self._provider_location(datos.get("ubicacion") or datos.get("ubicacion_id"))
        if ubicacion:
            datos["ubicacion"] = ubicacion["nombre"]
            datos["ubicacion_id"] = ubicacion["id"]
        datos.pop("inicio", None)
        datos.pop("fin", None)
        return datos

    def _crear_propuesta(self, operacion, datos, *, reserva_id=None, codigo=None, reserva_version=None):
        self._modificacion_por_antelacion = None
        if self._propuesta_pendiente_id:
            anterior = self._propuestas.get(self._propuesta_pendiente_id)
            if anterior and anterior["estado"] == "pendiente":
                anterior["estado"] = "reemplazada"
        propuesta_id = secrets.token_urlsafe(18)
        expira = datetime.now(timezone.utc) + timedelta(minutes=5)
        datos_publicos = {
            campo: datos.get(campo)
            for campo in ("fecha", "hora", "personas", "ubicacion", "nombre")
            if datos.get(campo) is not None
        }
        if datos.get("telefono"):
            datos_publicos["telefono_capturado"] = True
            datos_publicos["telefono_origen"] = self._telefono_origen or "cliente"
            # El identificador de llamada es privado: solo un número dictado
            # expresamente por el cliente puede volver a verbalizarse.
            if self._telefono_origen == "cliente":
                datos_publicos["telefono_para_voz"] = _telefono_para_voz(datos["telefono"])
        if datos_publicos.get("hora"):
            datos_publicos["hora_para_voz"] = _hora_para_voz(datos_publicos["hora"])
        propuesta = {
            "id": propuesta_id,
            "operacion": operacion,
            "datos": dict(datos),
            "reserva_id": reserva_id,
            "codigo": codigo,
            "reserva_version": reserva_version,
            "creada_turno": self._numero_turno_cliente,
            "presentada": False,
            "turno_presentado": None,
            "expira": expira,
            "estado": "pendiente",
            "resultado": None,
        }
        self._propuestas[propuesta_id] = propuesta
        self._propuesta_pendiente_id = propuesta_id
        self._flujo_reserva_activo = True
        self._log_estado("propuesta_creada", propuesta)
        return {
            "estado": "propuesta_preparada",
            "proposal_id": propuesta_id,
            "operacion": operacion,
            "datos": datos_publicos,
            "expires_at": expira.isoformat(),
        }

    def _obtener_propuesta_pendiente(self, operacion=None):
        if not self._propuesta_pendiente_id:
            return None
        propuesta = self._propuestas.get(self._propuesta_pendiente_id)
        if not propuesta or propuesta.get("estado") != "pendiente":
            return None
        if operacion is not None and propuesta.get("operacion") != operacion:
            return None
        return propuesta

    def _invalidar_propuesta_por_antelacion(self):
        propuesta = self._obtener_propuesta_pendiente()
        if propuesta:
            propuesta["estado"] = "invalidada"
            self._log_estado("propuesta_invalidada_por_antelacion", propuesta)
        self._propuesta_pendiente_id = None

    def _preparar_reserva(self, args):
        datos = self._normalizar_datos(args)
        bloqueo_fecha = validar_fecha_disponibilidad(
            datos.get("fecha"),
            args.get("dia_semana_indicado"),
            solo_cierre=True,
        )
        if bloqueo_fecha:
            return self._limpiar_resultado(bloqueo_fecha)
        bloqueo_origen = self._validar_origen_disponibilidad(datos)
        if bloqueo_origen:
            return bloqueo_origen
        if grupo_supera_limite_asistente(datos.get("personas")):
            return bloqueo_grupo_grande(incluir_transferencia=True)
        telefono_explicito = datos.get("telefono")
        telefono_explicito_normalizado = re.sub(r"\D", "", str(telefono_explicito or ""))
        if telefono_explicito_normalizado.startswith("34") and len(telefono_explicito_normalizado) == 11:
            telefono_explicito_normalizado = telefono_explicito_normalizado[2:]
        # Con caller ID, un valor de herramienta no basta para sustituirlo:
        # debe aparecer literalmente en el turno del cliente. Esto impide que
        # un número alucinado reemplace al identificador de llamada.
        if (
            self._telefono_llamante
            and telefono_explicito_normalizado
            and telefono_explicito_normalizado != self._telefono_llamante
            and telefono_explicito_normalizado not in re.sub(r"\D", "", self._ultimo_texto_cliente)
        ):
            datos.pop("telefono", None)
            telefono_explicito = None
        if telefono_explicito:
            # El contrato de la herramienta exige que este valor proceda de
            # un número dictado expresamente, nunca de una inferencia.
            pass
        elif self._telefono_llamante:
            datos["telefono"] = self._telefono_contacto or self._telefono_llamante
        elif self._telefono_contacto:
            datos["telefono"] = self._telefono_contacto
        requeridos = ("fecha", "hora", "personas", "nombre", "telefono") if Config.ALCHIFY_MODE == "integrated" else ("fecha", "hora", "personas", "ubicacion", "nombre", "telefono")
        faltantes = [campo for campo in requeridos if not str(datos.get(campo, "")).strip()]
        if faltantes:
            return {"estado": "datos_incompletos", "datos_faltantes": faltantes}
        nombre_valido, nombre = validar_nombre_titular(datos.get("nombre"))
        if not nombre_valido:
            return {"estado": "datos_incompletos", "datos_faltantes": ["nombre"]}
        datos["nombre"] = nombre
        telefono = re.sub(r"\D", "", str(datos["telefono"]))
        if telefono.startswith("34") and len(telefono) == 11:
            telefono = telefono[2:]
        if len(telefono) != 9:
            return {"estado": "telefono_invalido", "campo": "telefono"}
        datos["telefono"] = telefono
        if args.get("telefono") and telefono != self._telefono_llamante:
            self._telefono_contacto = telefono
            self._telefono_origen = "cliente"
        elif self._telefono_llamante:
            self._telefono_contacto = self._telefono_llamante
            self._telefono_origen = "llamante"
        disponibilidad = self._limpiar_resultado(ejecutar_herramienta_live(
            "comprobar_disponibilidad",
            {campo: datos[campo] for campo in ("fecha", "hora", "personas", "ubicacion")},
            self.gestor,
        ))
        if not disponibilidad.get("disponible"):
            if disponibilidad.get("estado") == "antelacion_insuficiente":
                self._invalidar_propuesta_por_antelacion()
            return disponibilidad
        return self._crear_propuesta("reserva", datos)

    def _validar_origen_comensales(self, personas, *, personas_base=None):
        """Rechaza comensales inválidos o que contradigan al cliente."""
        ok_personas, personas_normalizadas = validar_personas(personas)
        ok_base, personas_base_normalizadas = validar_personas(personas_base)
        if (
            ok_personas
            and ok_base
            and personas_normalizadas == personas_base_normalizadas
        ):
            return None
        if (
            not ok_personas
            or self._personas_confirmadas_cliente is None
            or (
                self._personas_confirmadas_cliente is not None
                and personas_normalizadas != self._personas_confirmadas_cliente
            )
        ):
            return {
                "estado": "datos_incompletos",
                "datos_faltantes": ["personas"],
            }
        return None

    def _validar_origen_disponibilidad(self, argumentos, *, base=None):
        base = base or {}
        bloqueo_personas = self._validar_origen_comensales(
            argumentos.get("personas"),
            personas_base=base.get("personas"),
        )
        if bloqueo_personas:
            return bloqueo_personas
        if self._hora_cliente_ambigua:
            self._turno_solicitud_aclaracion_hora = self._numero_turno_cliente
            return {
                "estado": "datos_ambiguos",
                "datos_faltantes": ["hora"],
                "razon": "El cliente indicó más de una hora y debe elegir una.",
            }
        if Config.ALCHIFY_MODE == "integrated" and not argumentos.get("ubicacion"):
            return None
        ubicacion = self._provider_location(argumentos.get("ubicacion"))
        ubicacion_base = self._provider_location(
            base.get("ubicacion") or base.get("ubicacion_id")
        )
        usa_ubicacion_base = bool(
            ubicacion
            and ubicacion_base
            and ubicacion["id"] == ubicacion_base["id"]
        )
        if (
            not usa_ubicacion_base
            and self._ubicacion_confirmada_cliente is None
            and not self._ubicacion_cliente_ambigua
        ):
            return {
                "estado": "datos_incompletos",
                "datos_faltantes": ["ubicacion"],
            }
        if self._ubicacion_cliente_ambigua:
            return {
                "estado": "datos_ambiguos",
                "datos_faltantes": ["ubicacion"],
                "razon": "El cliente indicó más de una zona y debe elegir una.",
            }
        if (
            self._ubicacion_confirmada_cliente is not None
            and (not ubicacion or ubicacion["id"] != self._ubicacion_confirmada_cliente)
        ):
            return {
                "estado": "datos_inconsistentes",
                "datos_faltantes": ["ubicacion"],
                "razon": "La zona no coincide con la elegida por el cliente.",
            }
        return None

    def _preparar_modificacion(self, args):
        propuesta_pendiente = self._obtener_modificacion_activa()
        codigo = str(
            args.get("codigo")
            or (propuesta_pendiente or {}).get("codigo")
            or ""
        ).strip()
        reserva = self._reservations().obtener_reserva_por_codigo(codigo) if codigo else None
        if not reserva:
            return {"estado": "reserva_no_encontrada", "codigo": codigo}
        base = {
            "fecha": reserva.get("fecha") or reserva.get("fecha_local"),
            "hora": reserva.get("hora") or reserva.get("hora_local"),
            "personas": reserva.get("personas"),
            "ubicacion": reserva.get("ubicacion_id"),
            "nombre": reserva.get("nombre"),
            "telefono": reserva.get("telefono"),
            "observaciones": reserva.get("observaciones"),
        }
        if (
            propuesta_pendiente
            and str(propuesta_pendiente.get("codigo") or "").strip() == codigo
        ):
            base.update(propuesta_pendiente.get("datos") or {})
        datos = self._normalizar_datos(args, base=base)
        ok_personas, personas = validar_personas(datos.get("personas"))
        if not ok_personas:
            return {"estado": "datos_invalidos", "campo": "personas", "razon": personas}
        ok_hora, hora = validar_fecha_hora_live(datos.get("fecha"), datos.get("hora"))
        if not ok_hora:
            return {"estado": "datos_invalidos", "campo": "fecha_hora", "razon": hora}
        datos["personas"] = personas
        datos["hora"] = hora
        if grupo_supera_limite_asistente(personas):
            return bloqueo_grupo_grande(incluir_transferencia=True)
        service = self._reservations()
        check = service.consultar_disponibilidad_reservas(
            datos["fecha"], datos["hora"], personas,
            exclude_reserva_id=reserva["id"],
            ubicacion_id=datos.get("ubicacion_id"), origen="voz",
        )
        if not check.get("available"):
            if check.get("reason") == "antelacion_insuficiente":
                self._invalidar_propuesta_por_antelacion()
                self._modificacion_por_antelacion = {"codigo": codigo, "datos": dict(datos)}
                return bloqueo_antelacion_para_voz(check)
            alternativas = check.get("alternatives") or []
            return {"estado": "sin_disponibilidad", "disponible": False, "alternativas": alternativas}
        self._modificacion_por_antelacion = None
        return self._crear_propuesta(
            "modificacion", datos, reserva_id=reserva["id"], codigo=codigo,
            reserva_version=reserva.get("actualizado_en"),
        )

    def _obtener_modificacion_activa(self):
        # Un bloqueo no es una propuesta confirmable, pero conserva el borrador
        # para que elegir otra hora no termine creando una segunda reserva.
        return self._obtener_propuesta_pendiente("modificacion") or self._modificacion_por_antelacion

    def _preparar_cancelacion(self, args):
        codigo = str(args.get("codigo") or "").strip()
        reserva = self._reservations().obtener_reserva_por_codigo(codigo) if codigo else None
        if not reserva:
            return {"estado": "reserva_no_encontrada", "codigo": codigo}
        datos = self._normalizar_datos({}, base={
            "fecha": reserva.get("fecha") or reserva.get("fecha_local"),
            "hora": reserva.get("hora") or reserva.get("hora_local"),
            "personas": reserva.get("personas"),
            "ubicacion": reserva.get("ubicacion_id"),
            "nombre": reserva.get("nombre"),
            "telefono": reserva.get("telefono"),
        })
        return self._crear_propuesta(
            "cancelacion", datos, reserva_id=reserva["id"], codigo=codigo,
            reserva_version=reserva.get("actualizado_en"),
        )

    def _confirmar_propuesta(self, operacion, args):
        propuesta_id_solicitada = str(args.get("proposal_id") or "")
        propuesta_id = propuesta_id_solicitada
        propuesta = self._propuestas.get(propuesta_id)
        # El identificador es estado interno del backend, no un dato del
        # cliente. Gemini puede omitirlo o alucinar uno aunque haya recibido
        # una propuesta válida. En ambos casos usamos la última propuesta
        # pendiente de la operación; el «sí» del turno siguiente sigue siendo
        # la autorización que permite ejecutar el cambio.
        if self._propuesta_pendiente_id and propuesta_id != self._propuesta_pendiente_id:
            pendiente = self._propuestas.get(self._propuesta_pendiente_id)
            if pendiente and pendiente.get("operacion") == operacion:
                propuesta_id = self._propuesta_pendiente_id
                propuesta = pendiente
                self._log_estado(
                    "propuesta_recuperada_automaticamente",
                    propuesta,
                    proposal_id_recibido=bool(propuesta_id_solicitada),
                )
        if not propuesta or propuesta["operacion"] != operacion:
            return {
                "exito": False,
                "estado": "propuesta_no_encontrada",
                "siguiente_paso": (
                    "No existe una propuesta válida para confirmar. No vuelvas a pedir "
                    "confirmación ni anuncies una reserva: recopila el dato pendiente y "
                    "usa preparar_reserva para obtener una propuesta real."
                ),
            }
        if propuesta["estado"] == "consumida":
            return dict(propuesta["resultado"])
        if propuesta["estado"] != "pendiente":
            return {"exito": False, "estado": f"propuesta_{propuesta['estado']}"}
        if datetime.now(timezone.utc) >= propuesta["expira"]:
            propuesta["estado"] = "expirada"
            return {"exito": False, "estado": "propuesta_expirada"}
        if not propuesta["presentada"] or self._numero_turno_cliente <= propuesta["creada_turno"]:
            return {"exito": False, "estado": "propuesta_no_presentada"}
        if self._numero_turno_cliente <= (propuesta.get("turno_presentado") or propuesta["creada_turno"]):
            return {"exito": False, "estado": "propuesta_no_presentada"}
        # Gemini decide semánticamente si el último turno acepta o rechaza la
        # propuesta y sólo debe invocar esta herramienta cuando la acepta.
        # No convertimos esa decisión en una lista de frases: en voz, una
        # aceptación natural puede adoptar muchas formas y la transcripción
        # tampoco siempre preserva las mismas palabras. Las barreras que sí
        # pertenecen al backend (propuesta existente, presentada y un turno
        # posterior) siguen siendo obligatorias justo arriba.
        self._log_estado("confirmacion_autorizada_por_herramienta", propuesta)
        if operacion in {"modificacion", "cancelacion"}:
            actual = self._reservations().obtener_reserva_por_codigo(propuesta["codigo"])
            version_esperada = propuesta.get("reserva_version")
            version_actual = actual.get("actualizado_en") if actual else None
            if not actual or (
                version_esperada is not None
                and str(version_actual) != str(version_esperada)
            ):
                propuesta["estado"] = "invalidada"
                self._propuesta_pendiente_id = None
                self._log_estado("propuesta_invalidada_reserva_cambiada", propuesta)
                return {"exito": False, "estado": "reserva_cambiada"}
        datos = propuesta["datos"]
        if operacion in {"reserva", "modificacion"} and grupo_supera_limite_asistente(datos.get("personas")):
            propuesta["estado"] = "invalidada"
            self._propuesta_pendiente_id = None
            return {"exito": False, **bloqueo_grupo_grande(incluir_transferencia=True)}
        if operacion == "reserva":
            nombre_herramienta = "crear_reserva"
            argumentos = {
                **datos,
                "ubicacion": datos.get("ubicacion_id") or datos.get("ubicacion"),
                "operation_key": propuesta_id,
            }
        elif operacion == "modificacion":
            nombre_herramienta = "modificar_reserva"
            argumentos = {
                "codigo": propuesta["codigo"], "fecha": datos["fecha"], "hora": datos["hora"],
                "personas": datos["personas"], "ubicacion": datos.get("ubicacion_id") or datos.get("ubicacion"),
                "operation_key": propuesta_id,
                "version_esperada": propuesta.get("reserva_version"),
                **({"observaciones": datos["observaciones"]} if "observaciones" in datos else {}),
            }
        else:
            nombre_herramienta = "cancelar_reserva"
            argumentos = {
                "codigo": propuesta["codigo"],
                "operation_key": propuesta_id,
                "version_esperada": propuesta.get("reserva_version"),
            }
        self._log_estado("ejecucion_iniciada", propuesta)
        resultado = self._limpiar_resultado(ejecutar_herramienta_live(nombre_herramienta, argumentos, self.gestor))
        self._log_estado("ejecucion_finalizada", propuesta, exito=bool(resultado.get("exito")))
        if resultado.get("exito"):
            self._reserva_observaciones_id = resultado.get("reserva_id") if operacion != "cancelacion" else None
            self._observaciones_borrador = UNSET
            if self._reserva_observaciones_id is not None:
                actual = self._reservations().obtener_reserva_por_id(self._reserva_observaciones_id)
                self._reserva_observaciones_version = actual.get("actualizado_en") if isinstance(actual, dict) else None
            propuesta["estado"] = "consumida"
            propuesta["resultado"] = resultado
            self._propuesta_pendiente_id = None
            self._flujo_reserva_activo = False
            self._log_estado("propuesta_confirmada", propuesta)
        elif resultado.get("alternativas") is not None or "disponibilidad" in str(resultado.get("razon", "")).casefold():
            if resultado.get("estado") == "antelacion_insuficiente" and operacion == "modificacion":
                self._modificacion_por_antelacion = {"codigo": propuesta["codigo"], "datos": dict(datos)}
            propuesta["estado"] = "invalidada"
            self._propuesta_pendiente_id = None
            resultado.setdefault("estado", "sin_disponibilidad")
            self._log_estado("propuesta_invalidada_sin_disponibilidad", propuesta)
        return resultado

    def _guardar_observaciones(self, argumentos):
        if Config.ALCHIFY_MODE != "complete":
            return {"exito": False, "estado": "funcionalidad_no_disponible"}
        if set(argumentos) != {"observaciones"}:
            return {"exito": False, "estado": "datos_invalidos", "campo": "observaciones"}
        try:
            value = normalize_observations(argumentos["observaciones"])
        except ValueError as error:
            return {"exito": False, "estado": "datos_invalidos", "razon": str(error)}
        propuesta = self._obtener_propuesta_pendiente()
        if propuesta and propuesta["operacion"] == "cancelacion":
            return {"exito": False, "estado": "gestion_no_admite_observaciones"}
        if propuesta or self._reserva_observaciones_id is None:
            self._observaciones_borrador = value
            if propuesta:
                propuesta["datos"]["observaciones"] = value
            return {"exito": True, "estado": "observaciones_en_borrador", "silencioso": True}
        result = self._reservations().actualizar_observaciones(
            self._reserva_observaciones_id, value, origen="voz", version_esperada=self._reserva_observaciones_version,
        )
        if result.get("ok"):
            actual = self._reservations().obtener_reserva_por_id(self._reserva_observaciones_id)
            if isinstance(actual, dict):
                self._reserva_observaciones_version = actual.get("actualizado_en")
        return {"exito": bool(result.get("ok")), "estado": "observaciones_guardadas" if result.get("ok") else result.get("reason"), "silencioso": True}

    def _procesar_sincrono(self, nombre, argumentos):
        if nombre == LiveToolName.SAVE_OBSERVATIONS:
            return self._guardar_observaciones(argumentos)
        if nombre in {LiveToolName.CHECK_AVAILABILITY, LiveToolName.PREPARE_RESERVATION} and not self._flujo_reserva_activo and self._reserva_observaciones_id is not None:
            self._reserva_observaciones_id = None
            self._reserva_observaciones_version = None
            self._observaciones_borrador = UNSET
        if nombre == LiveToolName.CURRENT_TIME and not _autoriza_consulta_hora_actual(
            self._ultimo_texto_cliente,
            flujo_reserva_activo=self._flujo_reserva_activo,
        ):
            return {
                "exito": False,
                "estado": "herramienta_no_autorizada",
                "razon": (
                    "El cliente no ha preguntado por la fecha u hora actuales ni ha usado "
                    "una referencia temporal relativa dentro de una gestión de reserva."
                ),
            }
        if nombre in RESERVATION_FLOW_TOOLS:
            self._flujo_reserva_activo = True
        if nombre == "abandonar_gestion_reserva":
            self._observaciones_borrador = UNSET
            self._reserva_observaciones_id = None
            self._reserva_observaciones_version = None
            self._modificacion_por_antelacion = None
            if self._propuesta_pendiente_id:
                propuesta = self._propuestas.get(self._propuesta_pendiente_id)
                if propuesta and propuesta["estado"] == "pendiente":
                    propuesta["estado"] = "abandonada"
                    self._log_estado("propuesta_abandonada", propuesta)
            self._propuesta_pendiente_id = None
            self._flujo_reserva_activo = False
            return {"exito": True, "estado": "gestion_abandonada"}
        if nombre == "preparar_reserva":
            modificacion_pendiente = self._obtener_modificacion_activa()
            if modificacion_pendiente:
                base = dict(modificacion_pendiente.get("datos") or {})
                candidatos = dict(base)
                for campo in ("fecha", "hora", "personas", "ubicacion"):
                    if argumentos.get(campo) is not None and str(argumentos.get(campo)).strip():
                        candidatos[campo] = argumentos.get(campo)
                bloqueo_origen = self._validar_origen_disponibilidad(
                    candidatos,
                    base=base,
                )
                if bloqueo_origen:
                    return bloqueo_origen
                cambios = {
                    "codigo": modificacion_pendiente.get("codigo"),
                    **{
                        campo: candidatos.get(campo)
                        for campo in ("fecha", "hora", "personas", "ubicacion")
                        if candidatos.get(campo) is not None
                    },
                }
                return self._preparar_modificacion(cambios)
            return self._preparar_reserva(argumentos)
        if nombre == "comprobar_disponibilidad":
            argumentos = self._ajustar_hora_por_meridiem(argumentos)
            modificacion_pendiente = self._obtener_modificacion_activa()
            base = dict((modificacion_pendiente or {}).get("datos") or {})
            candidatos = dict(base)
            candidatos.update({
                campo: argumentos.get(campo)
                for campo in ("fecha", "hora", "personas", "ubicacion")
                if argumentos.get(campo) is not None and str(argumentos.get(campo)).strip()
            })
            bloqueo_fecha = validar_fecha_disponibilidad(
                candidatos.get("fecha"),
                argumentos.get("dia_semana_indicado"),
                solo_cierre=True,
            )
            if bloqueo_fecha:
                return self._limpiar_resultado(bloqueo_fecha)

            hora_candidata = str(candidatos.get("hora") or "").strip()
            if self._hora_cliente_ambigua and _es_hora_tecnica(hora_candidata):
                puede_resolver = (
                    self._turno_solicitud_aclaracion_hora is not None
                    and self._numero_turno_cliente > self._turno_solicitud_aclaracion_hora
                    and hora_candidata in self._horas_candidatas_ambiguas
                )
                if puede_resolver:
                    self._hora_cliente_ambigua = False
                    self._horas_candidatas_ambiguas = {hora_candidata}
                    self._turno_solicitud_aclaracion_hora = None
                else:
                    self._horas_candidatas_ambiguas.add(hora_candidata)
            bloqueo_origen = self._validar_origen_disponibilidad(
                candidatos,
                base=base,
            )
            if bloqueo_origen:
                return bloqueo_origen
            if self._turno_disponibilidad_consultado == self._numero_turno_cliente:
                return {
                    "estado": "datos_ambiguos",
                    "datos_faltantes": ["hora"],
                    "razon": (
                        "Solo se puede comprobar una hora concreta por turno; "
                        "el cliente debe elegir una única hora antes de otra consulta."
                    ),
                }
            self._turno_disponibilidad_consultado = self._numero_turno_cliente
            if grupo_supera_limite_asistente(candidatos.get("personas")):
                return bloqueo_grupo_grande(incluir_transferencia=True)
            if modificacion_pendiente:
                return self._preparar_modificacion({
                    "codigo": modificacion_pendiente.get("codigo"),
                    **{
                        campo: candidatos.get(campo)
                        for campo in ("fecha", "hora", "personas", "ubicacion")
                        if candidatos.get(campo) is not None
                    },
                })
        if nombre == "preparar_modificacion":
            return self._preparar_modificacion(argumentos)
        if nombre == "preparar_cancelacion":
            return self._preparar_cancelacion(argumentos)
        if nombre in CONFIRMATION_OPERATIONS:
            return self._confirmar_propuesta(CONFIRMATION_OPERATIONS[nombre], argumentos)
        resultado = ejecutar_herramienta_live(nombre, argumentos, self.gestor)
        if resultado.get("estado") == "antelacion_insuficiente":
            self._invalidar_propuesta_por_antelacion()
        return self._limpiar_resultado(resultado)

    def _clave_semantica(self, nombre, argumentos):
        if nombre in CONFIRMATION_TOOLS:
            # Gemini puede repetir la misma function call con otro id o sin
            # proposal_id. Una respuesta del cliente autoriza como máximo una
            # ejecución por operación y turno.
            return self._numero_turno_cliente, nombre
        if nombre != "comprobar_disponibilidad":
            return None
        # Solo se deduplican reintentos semánticamente idénticos. No mezclar
        # zonas/horas distintas: hacerlo convirtió el comedor en terraza en la
        # llamada 234.
        campos = ("fecha", "hora", "personas", "ubicacion", "dia_semana_indicado")
        normalizados = tuple(str(argumentos.get(campo) or "").strip().casefold() for campo in campos)
        return self._numero_turno_cliente, nombre, normalizados

    def _solicitar_confirmacion_transferencia(self):
        self._confirmacion_transferencia_pendiente = True
        self._turno_solicitud_transferencia = self._numero_turno_cliente
        return {"exito": True, "estado": "confirmacion_transferencia_pendiente"}

    def _validar_transferencia(self):
        if (
            not self._confirmacion_transferencia_pendiente
            or self._turno_solicitud_transferencia is None
            or self._numero_turno_cliente <= self._turno_solicitud_transferencia
        ):
            return {
                "exito": False,
                "razon": (
                    "PROHIBIDO TRANSFERIR TODAVÍA. Debes usar primero "
                    "solicitar_confirmacion_transferencia y recibir una respuesta afirmativa "
                    "del cliente en el turno siguiente."
                ),
            }
        self._confirmacion_transferencia_pendiente = False
        self._turno_solicitud_transferencia = None
        return None

    def _ejecutar_herramienta_sincrona(self, nombre, argumentos):
        if self.logger:
            self.logger(f"[LIVE] Ejecutando herramienta nativa: {nombre}({argumentos})")
        
        try:
            resultado = _hacer_serializable(self._procesar_sincrono(nombre, argumentos))
        except ProviderError as error:
            resultado = {
                "exito": False,
                "estado": error.code,
                "razon": error.message,
                "resultado_incierto": error.uncertain,
            }
        resultado = _anotar_horas_para_voz(
            resultado,
            hora_solicitada=(
                argumentos.get("hora")
                if nombre in {"comprobar_disponibilidad", "preparar_modificacion"}
                else None
            ),
        )
        
        if self.logger:
            self.logger(f"[LIVE] Resultado herramienta {nombre}: {resultado}")
            
        return resultado

    async def _ejecutar_turno(self, nombre, argumentos):
        async with self._turno_lock:
            return await asyncio.to_thread(self._ejecutar_herramienta_sincrona, nombre, argumentos)

    async def procesar(self, tool_call_id, nombre, argumentos):
        """Procesa una llamada exactamente una vez por identificador de Gemini."""
        if not tool_call_id:
            raise ValueError("tool_call_id no puede estar vacío")

        argumentos = dict(argumentos or {})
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
