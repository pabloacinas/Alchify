"""Puente entre function calling de Gemini Live y el núcleo síncrono."""

import asyncio
import json
import re
import secrets
import unicodedata
from collections import OrderedDict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID
from google.genai import types

from alchify.voice.live.tools import ejecutar_herramienta_live
from alchify.reservations.service import ServicioReservasReal
from alchify.reservations.validators import (
    normalizar_ubicacion,
    validar_fecha_hora_live,
    validar_personas,
)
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
        r"(?:si|sí|correcto|confirmo|vale|de acuerdo|es correcto|perfecto|adelante|esta bien|está bien|todo correcto)"
        r"(?:\s+(?:si|sí|correcto|confirmo|vale|de acuerdo|es correcto|perfecto|adelante|esta bien|está bien|todo correcto|por favor))*",
        texto,
    ))


def _clasificar_confirmacion(texto):
    """Acepta confirmaciones naturales sin confundir preguntas o correcciones."""
    normalizado = _normalizar_texto_ubicacion(texto)
    limpio = re.sub(r"[^\w\s]", " ", normalizado)
    limpio = re.sub(r"\s+", " ", limpio).strip()
    if re.search(r"\b(no|incorrecto|incorrecta|cambia|cambiar|corrige|corregir|mejor|excepto|salvo)\b", limpio):
        return "correccion"
    if re.search(r"\d", limpio):
        return "correccion"
    if "?" in str(texto) or "¿" in str(texto):
        return "ambigua"
    if _es_confirmacion_afirmativa(texto) or re.search(
        r"\b(si|sí|confirmo|confírmala|confirmala|adelante|correcto|vale|perfecto)\b", limpio,
    ):
        return "afirmativa"
    return "ambigua"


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
    franja = "de la tarde" if 13 <= horas < 20 else "de la noche" if horas >= 20 else "de la mañana"
    return f"{articulo} {_NUMEROS_PARA_VOZ[hora_12]}{minutos_voz} {franja}"


def _menciona_personas(texto):
    normalizado = _normalizar_texto_ubicacion(texto)
    return bool(re.search(
        r"\b\d+\s+(?:personas?|comensales?)\b|"
        r"\b(?:somos|seremos|seriamos|seríamos|vamos a (?:ser|hacer)|para)\s+\d+\b",
        normalizado,
    ))


def _menciona_fecha(texto):
    normalizado = _normalizar_texto_ubicacion(texto)
    return bool(re.search(
        r"\b(hoy|manana|mañana|lunes|martes|miercoles|miércoles|jueves|viernes|sabado|sábado|domingo)\b|"
        r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
        normalizado,
    ))


def _menciona_hora(texto):
    normalizado = _normalizar_texto_ubicacion(texto)
    return bool(re.search(
        r"\b(?:a\s+)?las\s+\d{1,2}(?::\d{2})?(?:\s+y\s+media)?\b|"
        r"\b\d{1,2}:\d{2}\b|\bmediodia\b|\bmedianoche\b",
        normalizado,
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
        self._ultimo_turno_es_confirmacion = False
        self._ultimo_texto_cliente = ""
        self._confirmacion_transferencia_pendiente = False
        self._transferencia_confirmada = False
        self._flujo_reserva_activo = False
        self._propuestas = {}
        self._propuesta_pendiente_id = None
        self._clasificacion_ultimo_turno = "ambigua"
        self._campos_explicitos_cliente = set()
        self._ubicacion_sugerida_id = None
        self._ubicacion_contextual_id = None

    @property
    def reserva_activa(self):
        return self._flujo_reserva_activo

    @property
    def flujo_reserva_activo(self):
        return self._flujo_reserva_activo

    def debe_retener_audio_proximo_turno(self):
        """Solo protege el commit crítico; el resto conversa en streaming."""
        if not self._propuesta_pendiente_id:
            return False
        propuesta = self._propuestas.get(self._propuesta_pendiente_id)
        return bool(
            propuesta
            and propuesta["estado"] == "pendiente"
            and propuesta["presentada"]
            and self._clasificacion_ultimo_turno == "afirmativa"
        )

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
        self._clasificacion_ultimo_turno = _clasificar_confirmacion(texto)
        if _menciona_fecha(texto):
            self._campos_explicitos_cliente.add("fecha")
        if _menciona_hora(texto):
            self._campos_explicitos_cliente.add("hora")
        if _menciona_personas(texto):
            self._campos_explicitos_cliente.add("personas")
        if self._confirmacion_transferencia_pendiente:
            self._transferencia_confirmada = self._ultimo_turno_es_confirmacion
            self._confirmacion_transferencia_pendiente = False
        for ubicacion in get_restaurant_config().locations:
            nombre_ubicacion = _normalizar_texto_ubicacion(ubicacion["nombre"])
            # Evita que una zona cuyo nombre sea parte de otra se seleccione
            # por accidente (por ejemplo, «Sala» frente a «Sala privada»).
            eleccion_directa = bool(re.search(
                # Una respuesta breve como «terraza, venga» o «comedor,
                # perfecto» es una elección explícita. La expresión anterior
                # exigía un espacio después de ^, por lo que esos turnos se
                # guardaban solo como contexto y no como zona seleccionada.
                r"(?:^\s*(?:(?:la|el)\s+)?"
                + re.escape(nombre_ubicacion)
                + r"(?!\w)|\b(?:en(?:\s+(?:la|el))?|prefiero|preferimos|quiero|queremos|seria|sería|reservar)\s+"
                + re.escape(nombre_ubicacion)
                + r"(?!\w)|\b(?:la\s+)?zona\s+es\s+"
                + re.escape(nombre_ubicacion)
                + r"(?!\w))",
                normalizado,
            ))
            if eleccion_directa or normalizado == nombre_ubicacion:
                self._ubicacion_confirmada = ubicacion["id"]
                self._ubicacion_contextual_id = ubicacion["id"]
                self._campos_explicitos_cliente.add("ubicacion")
                break
            if re.search(r"(?<!\w)" + re.escape(nombre_ubicacion) + r"(?!\w)", normalizado):
                # Una pregunta sobre una zona no es todavía una elección, pero
                # permite entender un «sí, esa zona» posterior del cliente.
                self._ubicacion_contextual_id = ubicacion["id"]

        if (
            self._ubicacion_sugerida_id is not None
            and self._clasificacion_ultimo_turno == "afirmativa"
        ):
            self._ubicacion_confirmada = self._ubicacion_sugerida_id
            self._campos_explicitos_cliente.add("ubicacion")
        self._ubicacion_sugerida_id = None

        if self._propuesta_pendiente_id:
            propuesta = self._propuestas.get(self._propuesta_pendiente_id)
            if propuesta and propuesta["estado"] == "pendiente" and propuesta["presentada"]:
                if self._clasificacion_ultimo_turno == "correccion":
                    propuesta["estado"] = "invalidada"
                    self._propuesta_pendiente_id = None
                    self._log_estado("propuesta_invalidada", propuesta)

    def registrar_turno_asistente(self, texto):
        """Marca que el modelo terminó una locución posterior a la propuesta."""
        normalizado = _normalizar_texto_ubicacion(texto)
        if re.search(r"\b(?:reservar|reserva).*\b(?:esa zona|alli)\b", normalizado):
            self._ubicacion_sugerida_id = (
                self._ubicacion_confirmada or self._ubicacion_contextual_id
            )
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

    def _db(self):
        servicio = self.gestor.servicio
        return servicio if isinstance(servicio, ServicioReservasReal) else getattr(servicio, "db", servicio)

    @staticmethod
    def _limpiar_resultado(resultado):
        if not isinstance(resultado, dict):
            return resultado
        return {
            clave: valor for clave, valor in resultado.items()
            if clave not in {"instruccion", "mensaje"}
        }

    def _normalizar_datos(self, args, *, base=None):
        datos = dict(base or {})
        for campo in ("fecha", "hora", "personas", "ubicacion", "nombre", "telefono"):
            if args.get(campo) is not None and str(args.get(campo)).strip():
                datos[campo] = args.get(campo)
        ubicacion = normalizar_ubicacion(datos.get("ubicacion") or datos.get("ubicacion_id"))
        if ubicacion:
            datos["ubicacion"] = ubicacion["nombre"]
            datos["ubicacion_id"] = ubicacion["id"]
        datos.pop("inicio", None)
        datos.pop("fin", None)
        return datos

    def _datos_pendientes_cliente(self, campos):
        return [campo for campo in campos if campo not in self._campos_explicitos_cliente]

    def _crear_propuesta(self, operacion, datos, *, reserva_id=None, codigo=None, reserva_version=None):
        if self._propuesta_pendiente_id:
            anterior = self._propuestas.get(self._propuesta_pendiente_id)
            if anterior and anterior["estado"] == "pendiente":
                anterior["estado"] = "reemplazada"
        propuesta_id = secrets.token_urlsafe(18)
        expira = datetime.now(timezone.utc) + timedelta(minutes=5)
        datos_publicos = {
            campo: datos.get(campo)
            for campo in ("fecha", "hora", "personas", "ubicacion", "nombre", "telefono")
            if datos.get(campo) is not None
        }
        if datos_publicos.get("telefono"):
            datos_publicos["telefono_para_voz"] = _telefono_para_voz(datos_publicos["telefono"])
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

    def _preparar_reserva(self, args):
        datos = self._normalizar_datos(args)
        requeridos = ("fecha", "hora", "personas", "ubicacion", "nombre", "telefono")
        faltantes = [campo for campo in requeridos if not str(datos.get(campo, "")).strip()]
        if faltantes:
            return {"estado": "datos_incompletos", "datos_faltantes": faltantes}
        pendientes = self._datos_pendientes_cliente(("fecha", "hora", "personas", "ubicacion"))
        if pendientes:
            return {"estado": "datos_pendientes_cliente", "datos_faltantes": pendientes}
        telefono = re.sub(r"\D", "", str(datos["telefono"]))
        if telefono.startswith("34") and len(telefono) == 11:
            telefono = telefono[2:]
        if len(telefono) != 9:
            return {"estado": "telefono_invalido", "campo": "telefono"}
        datos["telefono"] = telefono
        disponibilidad = self._limpiar_resultado(ejecutar_herramienta_live(
            "comprobar_disponibilidad",
            {campo: datos[campo] for campo in ("fecha", "hora", "personas", "ubicacion")},
            self.gestor,
        ))
        if not disponibilidad.get("disponible"):
            return disponibilidad
        return self._crear_propuesta("reserva", datos)

    def _preparar_modificacion(self, args):
        codigo = str(args.get("codigo") or "").strip().upper()
        reserva = self._db().obtener_reserva_por_codigo(codigo) if codigo else None
        if not reserva:
            return {"estado": "reserva_no_encontrada", "codigo": codigo}
        base = {
            "fecha": reserva.get("fecha") or reserva.get("fecha_local"),
            "hora": reserva.get("hora") or reserva.get("hora_local"),
            "personas": reserva.get("personas"),
            "ubicacion": reserva.get("ubicacion_id"),
            "nombre": reserva.get("nombre"),
            "telefono": reserva.get("telefono"),
        }
        datos = self._normalizar_datos(args, base=base)
        ok_personas, personas = validar_personas(datos.get("personas"))
        if not ok_personas:
            return {"estado": "datos_invalidos", "campo": "personas", "razon": personas}
        ok_hora, hora = validar_fecha_hora_live(datos.get("fecha"), datos.get("hora"))
        if not ok_hora:
            return {"estado": "datos_invalidos", "campo": "fecha_hora", "razon": hora}
        datos["personas"] = personas
        datos["hora"] = hora
        mesas = self._db().encontrar_combinacion_mesas_disponibles(
            datos["fecha"], datos["hora"], personas,
            exclude_reserva_id=reserva["id"], ubicacion_id=datos.get("ubicacion_id"),
        )
        if not mesas:
            alternativas = self._db().buscar_huecos_alternativos(
                datos["fecha"], datos["hora"], personas, ubicacion_id=datos.get("ubicacion_id")
            )
            return {"estado": "sin_disponibilidad", "disponible": False, "alternativas": alternativas}
        return self._crear_propuesta(
            "modificacion", datos, reserva_id=reserva["id"], codigo=codigo,
            reserva_version=reserva.get("actualizado_en"),
        )

    def _preparar_cancelacion(self, args):
        codigo = str(args.get("codigo") or "").strip().upper()
        reserva = self._db().obtener_reserva_por_codigo(codigo) if codigo else None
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
        propuesta_id = str(args.get("proposal_id") or "")
        propuesta = self._propuestas.get(propuesta_id)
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
        self._log_estado(
            "confirmacion_clasificada", propuesta,
            clasificacion=self._clasificacion_ultimo_turno,
        )
        if self._clasificacion_ultimo_turno != "afirmativa":
            self._log_estado("confirmacion_rechazada", propuesta, clasificacion=self._clasificacion_ultimo_turno)
            return {
                "exito": False,
                "estado": "confirmacion_ambigua",
                "clasificacion": self._clasificacion_ultimo_turno,
            }
        if operacion in {"modificacion", "cancelacion"}:
            actual = self._db().obtener_reserva_por_codigo(propuesta["codigo"])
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
        if operacion == "reserva":
            nombre_herramienta = "crear_reserva"
            argumentos = {**datos, "ubicacion": datos.get("ubicacion_id") or datos.get("ubicacion")}
        elif operacion == "modificacion":
            nombre_herramienta = "modificar_reserva"
            argumentos = {
                "codigo": propuesta["codigo"], "fecha": datos["fecha"], "hora": datos["hora"],
                "personas": datos["personas"], "ubicacion": datos.get("ubicacion_id") or datos.get("ubicacion"),
            }
        else:
            nombre_herramienta = "cancelar_reserva"
            argumentos = {"codigo": propuesta["codigo"]}
        self._log_estado("ejecucion_iniciada", propuesta)
        resultado = self._limpiar_resultado(ejecutar_herramienta_live(nombre_herramienta, argumentos, self.gestor))
        self._log_estado("ejecucion_finalizada", propuesta, exito=bool(resultado.get("exito")))
        if resultado.get("exito"):
            propuesta["estado"] = "consumida"
            propuesta["resultado"] = resultado
            self._propuesta_pendiente_id = None
            self._flujo_reserva_activo = False
            self._log_estado("propuesta_confirmada", propuesta)
        elif resultado.get("alternativas") is not None or "disponibilidad" in str(resultado.get("razon", "")).casefold():
            propuesta["estado"] = "invalidada"
            self._propuesta_pendiente_id = None
            resultado.setdefault("estado", "sin_disponibilidad")
            self._log_estado("propuesta_invalidada_sin_disponibilidad", propuesta)
        return resultado

    def _procesar_sincrono(self, nombre, argumentos):
        herramientas_flujo = {
            "comprobar_disponibilidad", "preparar_reserva", "confirmar_reserva",
            "consultar_reserva", "preparar_modificacion", "confirmar_modificacion",
            "preparar_cancelacion", "confirmar_cancelacion",
        }
        if nombre in herramientas_flujo:
            self._flujo_reserva_activo = True
        if nombre == "abandonar_gestion_reserva":
            if self._propuesta_pendiente_id:
                propuesta = self._propuestas.get(self._propuesta_pendiente_id)
                if propuesta and propuesta["estado"] == "pendiente":
                    propuesta["estado"] = "abandonada"
                    self._log_estado("propuesta_abandonada", propuesta)
            self._propuesta_pendiente_id = None
            self._flujo_reserva_activo = False
            return {"exito": True, "estado": "gestion_abandonada"}
        if nombre == "preparar_reserva":
            return self._preparar_reserva(argumentos)
        if nombre == "preparar_modificacion":
            return self._preparar_modificacion(argumentos)
        if nombre == "preparar_cancelacion":
            return self._preparar_cancelacion(argumentos)
        confirmaciones = {
            "confirmar_reserva": "reserva",
            "confirmar_modificacion": "modificacion",
            "confirmar_cancelacion": "cancelacion",
        }
        if nombre in confirmaciones:
            return self._confirmar_propuesta(confirmaciones[nombre], argumentos)
        resultado = ejecutar_herramienta_live(nombre, argumentos, self.gestor)
        return self._limpiar_resultado(resultado)

    def _argumentos_autorizados(self, nombre, argumentos):
        argumentos = dict(argumentos or {})
        if nombre in {"comprobar_disponibilidad", "preparar_reserva"}:
            requeridos = ("fecha", "hora", "personas", "ubicacion")
            faltantes = [campo for campo in requeridos if not str(argumentos.get(campo, "")).strip()]
            if faltantes:
                return argumentos, {"estado": "datos_incompletos", "datos_faltantes": faltantes}
            pendientes = self._datos_pendientes_cliente(requeridos)
            if pendientes:
                return argumentos, {"estado": "datos_pendientes_cliente", "datos_faltantes": pendientes}
            if self._ubicacion_confirmada is None:
                return argumentos, {"estado": "datos_incompletos", "datos_faltantes": ["ubicacion"]}
            seleccion = normalizar_ubicacion(self._ubicacion_confirmada)
            argumentos["ubicacion"] = seleccion["nombre"] if seleccion else None
        elif nombre == "preparar_modificacion" and argumentos.get("ubicacion"):
            if self._ubicacion_confirmada is None:
                return argumentos, {"estado": "ubicacion_no_confirmada"}
            seleccion = normalizar_ubicacion(self._ubicacion_confirmada)
            argumentos["ubicacion"] = seleccion["nombre"] if seleccion else None
        return argumentos, None

    def _clave_semantica(self, nombre, argumentos):
        if nombre != "comprobar_disponibilidad":
            return None
        payload = json.dumps(argumentos, ensure_ascii=False, sort_keys=True, default=str)
        return self._numero_turno_cliente, nombre, payload

    def _solicitar_confirmacion_transferencia(self):
        self._confirmacion_transferencia_pendiente = True
        self._transferencia_confirmada = False
        return {"exito": True, "estado": "confirmacion_transferencia_pendiente"}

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

    def _ejecutar_herramienta_sincrona(self, nombre, argumentos):
        if self.logger:
            self.logger(f"[LIVE] Ejecutando herramienta nativa: {nombre}({argumentos})")
        
        resultado = _hacer_serializable(self._procesar_sincrono(nombre, argumentos))
        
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
