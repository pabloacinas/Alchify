import json
import re
import secrets
import string
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from alchify.config import Config
from alchify.restaurant.automation import assistant_group_threshold, booking_notice_minutes
from alchify.reservations.policy import requires_restaurant_confirmation
from alchify.llm.chat import generar_respuesta
from alchify.messaging.service import canal_para_cliente, enviar_comprobante_reserva_async, enviar_cancelacion_async
from alchify.reservations.service import ServicioReservasReal
from alchify.reservations.validators import fecha_es_abierta, hora_en_horario_cocina
from alchify.restaurant.schedule import closed_days_text
from alchify.restaurant.runtime import get_restaurant_config


def _locations():
    return get_restaurant_config().locations


class GestorReservas:
    def __init__(self, llm_client=None):
        self.servicio = ServicioReservasReal()
        self.llm_client = llm_client
        self.ultima_mesas_asignadas = []
        self.reset()

    def reset(self):
        self.reserva_en_curso = False
        self.estado = "INACTIVO"
        self.datos = {
            "fecha": None,
            "hora": None,
            "personas": None,
            "ubicacion": None,
            "nombre": None,
            "telefono": None,
            "observaciones": None,
            "mesa_pks": [],
            "codigo_confirmacion": None
        }
        self.datos_confirmados_por_usuario = False
        self.disponibilidad_comprobada = False
        self.alternativas = []
        self.bloqueo_antelacion = None
        self.ultima_respuesta_sistema = ""
        self.ultima_accion = None
        self.interrupcion_detectada = False
        self.accion_mc = None
        self.reserva_mc = None
        self.reservas_candidatas_mc = []
        self.nuevos_datos_mc = {"fecha": None, "hora": None, "personas": None}

    def es_hora_en_horario_cocina(self, hora_str, fecha=None):
        """
        Valida si una hora está dentro de los turnos configurados de comida o cena.
        """
        fecha = fecha or (self.datos.get("fecha") if hasattr(self, "datos") else None)
        try:
            fecha = datetime.strptime(fecha, "%d/%m/%Y").date() if fecha else None
        except (TypeError, ValueError):
            fecha = None
        return hora_en_horario_cocina(hora_str, fecha)

    def es_fecha_valida(self, fecha_str):
        """
        Comprueba si el restaurante está abierto ese día.
        """
        return fecha_es_abierta(fecha_str)

    def detectar_intencion(self, mensaje):
        msg = mensaje.lower().strip()
        palabras_clave = [
            "reservar",
            "reserva",
            "mesa",
            "quiero reservar",
            "hacer una reserva",
            "tenéis mesa",
            "tienen mesa",
            "hay sitio",
            "hay hueco"
        ]
        return any(palabra in msg for palabra in palabras_clave)

    def hay_flujo_reserva_activo(self):
        return self.reserva_en_curso or self.estado != "INACTIVO"

    def _generar_mensaje_cambios(self, cambios):
        """Genera un mensaje descriptivo sobre los datos que el usuario ha corregido."""
        partes = []
        if "fecha" in cambios:
            partes.append(f"la fecha al {cambios['fecha']}")
        if "hora" in cambios:
            partes.append(f"la hora a las {cambios['hora']}")
        if "personas" in cambios:
            partes.append(f"el número de personas a {cambios['personas']}")
        if "ubicacion" in cambios:
            partes.append(f"la ubicación a {cambios['ubicacion']}")
        if "nombre" in cambios:
            partes.append(f"el nombre a {cambios['nombre']}")
        if "telefono" in cambios:
            partes.append(f"el teléfono a {cambios['telefono']}")

        if not partes:
            return ""
        if len(partes) == 1:
            return f"De acuerdo, he actualizado {partes[0]}."
        return f"De acuerdo, he actualizado {', '.join(partes[:-1])} y {partes[-1]}."

    def procesar_turno(self, mensaje):
        msg_lower = mensaje.lower().strip()
        
        if self.estado == "INACTIVO":
            if any(p in msg_lower for p in ["cancelar", "anular"]):
                self.estado = "PIDIENDO_CODIGO_MC"
                self.accion_mc = "CANCELAR"
                self.ultima_respuesta_sistema = "De acuerdo, vamos a cancelar tu reserva. Por favor, indícame tu código de confirmación de 6 dígitos. Si no lo sabes, dime el nombre a la que está la reserva."
                return self.ultima_respuesta_sistema
            elif any(p in msg_lower for p in ["modificar", "cambiar", "retrasar", "adelantar"]):
                self.estado = "PIDIENDO_CODIGO_MC"
                self.accion_mc = "MODIFICAR"
                self.ultima_respuesta_sistema = "De acuerdo, vamos a modificar tu reserva. Por favor, indícame tu código de confirmación de 6 dígitos. Si no lo sabes, dime el nombre a la que está la reserva."
                return self.ultima_respuesta_sistema

        respuesta_mc = self._procesar_estados_mc(mensaje)
        if respuesta_mc:
            self.ultima_respuesta_sistema = respuesta_mc
            return respuesta_mc

        if self.estado == "CONFIRMANDO_DATOS":
            msg_l = (mensaje or "").lower().strip()
            palabras_confirmacion = ["si", "sí", "vale", "correcto", "perfecto", "ok", "confirmar", "confirmo", "de acuerdo", "estupendo", "eso es", "exacto", "genial", "bien"]
            palabras_negacion = ["no", "cambiar", "cambio", "modificar", "otra", "mal", "equivocad", "cancelar"]
            if any(p in msg_l for p in palabras_confirmacion) and not any(n in msg_l for n in palabras_negacion):
                self.datos_confirmados_por_usuario = True
                self.actualizar_estado()
            else:
                if any(n in msg_l for n in ["no", "incorrecto", "mal", "equivocado"]) and len(msg_l.split()) <= 3:
                    return "¿Qué dato te gustaría modificar? (fecha, hora, personas, ubicación, nombre o teléfono)"

        # Guardar snapshot de datos antes de extraer para detectar cambios
        datos_antes = self.datos.copy()
        self.interrupcion_detectada = False
        self.extraer_datos(mensaje, self.estado)

        if getattr(self, "interrupcion_detectada", False):
            self.interrupcion_detectada = False
            estado_pendiente = self.generar_respuesta_controlada()
            return {
                "tipo": "interrupcion",
                "pregunta": mensaje,
                "estado_pendiente": estado_pendiente
            }

        # Detectar qué campos han cambiado (solo los que tenían un valor previo)
        cambios = {}
        for campo in ["fecha", "hora", "personas", "ubicacion", "nombre", "telefono"]:
            if datos_antes[campo] is not None and self.datos[campo] != datos_antes[campo]:
                cambios[campo] = self.datos[campo]

        # Si hubo correcciones en fecha/hora/personas/ubicacion, forzar re-check de disponibilidad
        if any(c in cambios for c in ["fecha", "hora", "personas", "ubicacion"]):
            self._reset_disponibilidad()

        self.actualizar_estado()

        # 1. Validar si el día está abierto según el horario del restaurante.
        if self.datos["fecha"] and not self.es_fecha_valida(self.datos["fecha"]):
            self.ultima_respuesta_sistema = (
                f"Lo siento, el restaurante permanece cerrado los {closed_days_text()}. "
                "¿Qué otro día te vendría bien?"
            )
            self.datos["fecha"] = None
            self._reset_disponibilidad()
            self.estado = "PIDIENDO_FECHA"
            return self.ultima_respuesta_sistema

        # 2. Validar si la hora está en horario de cocina
        if self.datos["hora"] and not self.es_hora_en_horario_cocina(self.datos["hora"]):
            self.ultima_respuesta_sistema = (
                "Lo siento, la cocina está cerrada a esa hora. Por favor, indícame otra hora de reserva."
            )
            self.datos["hora"] = None  # Resetear para pedir de nuevo
            self.actualizar_estado()
            return self.ultima_respuesta_sistema

        if self.estado == "COMPROBANDO_DISPONIBILIDAD":
            self.comprobar_disponibilidad()
            self.actualizar_estado()

        # Generar mensaje de cambios si los hubo
        prefijo_cambios = self._generar_mensaje_cambios(cambios) if cambios else ""

        if self.estado == "LISTO":
            fecha_iso = self.servicio.normalizar_fecha(self.datos["fecha"])
            codigo_confirmacion = self._generar_codigo_confirmacion()
            
            resultado = self.servicio.crear_reserva_confirmada(
                fecha_iso,
                self.datos["hora"],
                self.datos["personas"],
                self.datos["nombre"],
                self.datos["telefono"],
                codigo_confirmacion,
                ubicacion_id=self.datos["ubicacion"],
                **({"observaciones": self.datos["observaciones"]} if self.datos.get("observaciones") else {}),
            )

            if resultado.get("ok"):
                if resultado.get("pendiente") or requires_restaurant_confirmation("asistente_textual"):
                    seguimiento = (
                        " Recibirás la decisión por el canal configurado cuando la revisen."
                        if canal_para_cliente()
                        else " El restaurante debe revisarla antes de que sea una reserva."
                    )
                    respuesta = (
                        "He enviado tu solicitud al equipo del restaurante. "
                        f"Todavía no está confirmada.{seguimiento}"
                    )
                    self.reset()
                    self.ultima_respuesta_sistema = respuesta
                    self.ultima_accion = "SOLICITUD_PENDIENTE"
                    return respuesta
                codigo_confirmacion = resultado.get("codigo_confirmacion") or codigo_confirmacion
                self.datos["codigo_confirmacion"] = codigo_confirmacion
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                
                resultado_envio = enviar_comprobante_reserva_async(
                    nombre=self.datos["nombre"],
                    fecha=fecha_mostrar,
                    hora=self.datos["hora"],
                    personas=self.datos["personas"],
                    telefono=self.datos["telefono"],
                    codigo_confirmacion=codigo_confirmacion,
                    observaciones=self.datos.get("observaciones"),
                    ubicacion=next(
                        (ubicacion["nombre"] for ubicacion in _locations() if ubicacion["id"] == self.datos["ubicacion"]),
                        self.datos["ubicacion"],
                    ),
                )
                
                respuesta = (
                    f"Reserva confirmada con éxito para {self.datos['personas']} personas el {self.datos['fecha']} "
                    f"a las {self.datos['hora']}, a nombre de {self.datos['nombre']}. "
                )
                if resultado_envio.get("ok"):
                    msg_envio = "WhatsApp" if resultado_envio["channel"] == "whatsapp" else "SMS"
                    respuesta += f"Te hemos enviado un comprobante por {msg_envio} con el código {codigo_confirmacion}. "
                respuesta += get_restaurant_config().reservation_farewell
                self.reset()
                self.ultimo_codigo_confirmacion = codigo_confirmacion
                self.ultima_mesas_asignadas = resultado.get("mesa_pks", [])
                self.ultima_respuesta_sistema = respuesta
                self.ultima_accion = "RESERVA_CONFIRMADA"
                return respuesta

            reason = resultado.get("reason", "")
            if reason == "antelacion_insuficiente":
                self.bloqueo_antelacion = resultado
                self.alternativas = resultado.get("alternativas", [])
                self.datos["mesa_pks"] = []
                self.datos_confirmados_por_usuario = False
                self.estado = "OFRECIENDO_ALTERNATIVAS"
                return self.generar_respuesta_controlada()
            if reason == "sin_disponibilidad":
                alternativas = resultado.get("alternativas") or []
                self.ultima_accion = "SIN_DISPONIBILIDAD"
                self._reset_disponibilidad()
                self.actualizar_estado()
                if alternativas:
                    return (
                        "Lo sentimos, pero justo en este momento se ha agotado la disponibilidad para esa hora. "
                        f"Puedo ofrecerte estas alternativas: {', '.join(alternativas)}."
                    )
                return "Lo sentimos, pero justo en este momento se ha agotado la disponibilidad para esa hora. ¿Quieres probar otra hora?"

            self.ultima_respuesta_sistema = (
                "Ha ocurrido un problema al guardar la reserva. "
                "Por favor, indícable de nuevo la hora y el número de personas."
            )
            self.ultima_accion = "ERROR_GUARDADO"
            self._reset_disponibilidad()
            self.actualizar_estado()
            return self.ultima_respuesta_sistema

        respuesta = self.generar_respuesta_controlada()
        # Anteponer el mensaje de cambios a la respuesta del flujo
        if prefijo_cambios:
            respuesta = f"{prefijo_cambios} {respuesta}"
        self.ultima_respuesta_sistema = respuesta
        print("DEBUG FECHA:", self.datos["fecha"])
        return respuesta

    def _iniciar_flujo_mc(self):
        fecha_mostrar = datetime.strptime(self.reserva_mc['fecha'], "%Y-%m-%d").strftime("%d/%m/%Y")
        detalles = f"Tienes una reserva a nombre de {self.reserva_mc['nombre']}, para {self.reserva_mc['personas']} personas, el día {fecha_mostrar} a las {self.reserva_mc['hora']}."
        
        if self.accion_mc == "CANCELAR":
            self.estado = "CONFIRMANDO_CANCELACION"
            return f"{detalles} ¿Confirmas que deseas cancelarla?"
        else:
            self.estado = "RECOPILANDO_DATOS_MODIFICACION"
            self.nuevos_datos_mc = {"fecha": None, "hora": None, "personas": None}
            return f"{detalles} ¿Qué datos quieres modificar?"

    def _procesar_estados_mc(self, mensaje):
        msg_lower = mensaje.lower().strip()

        if self.estado == "PIDIENDO_CODIGO_MC":
            codigo = self._extraer_codigo_confirmacion(mensaje)
            if codigo:
                reserva = self.servicio.obtener_reserva_por_codigo(codigo)
                if reserva:
                    self.reserva_mc = reserva
                    return self._iniciar_flujo_mc()
                else:
                    return "No he encontrado ninguna reserva activa con ese código. ¿Puedes repetirlo o decirme a qué nombre está?"
            else:
                self._extraer_nombre_regex(mensaje, "PIDIENDO_NOMBRE")
                nombre = self.datos.get("nombre")
                if not nombre:
                    nombre = self._limpiar_nombre(mensaje)
                if nombre:
                    reservas = self.servicio.obtener_reservas_por_nombre(nombre)
                    if not reservas:
                        return f"No he encontrado reservas a nombre de {nombre}. ¿Puedes repetirlo o decirme el código?"
                    elif len(reservas) == 1:
                        self.reserva_mc = reservas[0]
                        return self._iniciar_flujo_mc()
                    else:
                        self.reservas_candidatas_mc = reservas
                        self.estado = "PIDIENDO_FECHA_HORA_MC"
                        return f"Veo que hay {len(reservas)} reservas a nombre de {nombre}. ¿Para qué día o hora era?"
                return "Por favor, indícame el código de confirmación o el nombre de la reserva."

        elif self.estado == "PIDIENDO_FECHA_HORA_MC":
            old_fecha = self.datos["fecha"]
            old_hora = self.datos["hora"]
            self._extraer_fecha_regex(msg_lower, None)
            self._extraer_hora_regex(msg_lower, None)
            fecha_buscada = self.servicio.normalizar_fecha(self.datos["fecha"]) if self.datos["fecha"] != old_fecha else None
            hora_buscada = self.datos["hora"] if self.datos["hora"] != old_hora else None
            
            self.datos["fecha"] = old_fecha
            self.datos["hora"] = old_hora

            coincidencias = []
            for r in self.reservas_candidatas_mc:
                if fecha_buscada and r["fecha"] != fecha_buscada: continue
                if hora_buscada and r["hora"] != hora_buscada: continue
                coincidencias.append(r)
            
            if len(coincidencias) == 1:
                self.reserva_mc = coincidencias[0]
                return self._iniciar_flujo_mc()
            elif len(coincidencias) > 1:
                return "Aún hay varias reservas que coinciden. ¿Puedes ser más específico con el día y la hora?"
            else:
                return "No he encontrado ninguna reserva que coincida con esos datos. ¿Puedes repetirme para qué día y hora era?"

        elif self.estado == "CONFIRMANDO_CANCELACION":
            if any(p in msg_lower for p in ["si", "sí", "vale", "ok", "confirmar", "perfecto", "claro"]):
                resultado_cancelacion = self.servicio.cancelar_reserva(self.reserva_mc["id"])
                if resultado_cancelacion == "cancelada" or resultado_cancelacion is True:
                    enviar_cancelacion_async(
                        self.reserva_mc["telefono"], self.reserva_mc.get("nombre")
                    )
                    self.reset()
                    self.ultima_accion = "CANCELACION_CONFIRMADA"
                    return "Tu reserva ha sido cancelada correctamente. ¡Esperamos verte en otra ocasión, hasta pronto!"
                if resultado_cancelacion == "ya_cancelada":
                    self.reset()
                    return "Esta reserva ya constaba como cancelada."
                else:
                    return "Ha habido un problema al cancelar tu reserva. Por favor, inténtalo más tarde."
            elif any(p in msg_lower for p in ["no", "espera", "cancelar", "equivocado"]):
                self.reset()
                return "De acuerdo, no cancelaremos la reserva. ¿En qué más puedo ayudarte?"
            return "¿Confirmas que deseas cancelar la reserva?"

        elif self.estado == "RECOPILANDO_DATOS_MODIFICACION":
            old_datos = self.datos.copy()
            old_nuevos_mc = self.nuevos_datos_mc.copy()
            self.datos = {"fecha": None, "hora": None, "personas": None, "ubicacion": None, "nombre": None, "telefono": None}
            self.extraer_datos(mensaje, "RECOPILANDO_DATOS_MODIFICACION")
            
            if self.datos["fecha"]: self.nuevos_datos_mc["fecha"] = self.datos["fecha"]
            if self.datos["hora"]: self.nuevos_datos_mc["hora"] = self.datos["hora"]
            if self.datos["personas"]: self.nuevos_datos_mc["personas"] = self.datos["personas"]
            
            self.datos = old_datos

            # Detectar qué campos cambiaron respecto a los valores anteriores de la modificación
            cambios_mc = {}
            fecha_ref = old_nuevos_mc.get("fecha") or datetime.strptime(self.reserva_mc['fecha'], "%Y-%m-%d").strftime("%d/%m/%Y")
            hora_ref = old_nuevos_mc.get("hora") or self.reserva_mc["hora"]
            personas_ref = old_nuevos_mc.get("personas") or self.reserva_mc["personas"]

            f_actual = self.nuevos_datos_mc["fecha"] or datetime.strptime(self.reserva_mc['fecha'], "%Y-%m-%d").strftime("%d/%m/%Y")
            h_actual = self.nuevos_datos_mc["hora"] or self.reserva_mc["hora"]
            p_actual = self.nuevos_datos_mc["personas"] or self.reserva_mc["personas"]

            if f_actual != fecha_ref:
                cambios_mc["fecha"] = f_actual
            if h_actual != hora_ref:
                cambios_mc["hora"] = h_actual
            if p_actual != personas_ref:
                cambios_mc["personas"] = p_actual

            if not self.nuevos_datos_mc["fecha"] and not self.nuevos_datos_mc["hora"] and not self.nuevos_datos_mc["personas"]:
                return "¿Qué deseas cambiar?"

            if not self.es_fecha_valida(f_actual):
                self.nuevos_datos_mc["fecha"] = None
                return "Ese día estamos cerrados. ¿Para qué otro día lo cambiamos?"
            if not self.es_hora_en_horario_cocina(h_actual, f_actual):
                self.nuevos_datos_mc["hora"] = None
                return "Esa hora está fuera del horario de cocina. ¿A qué otra hora?"

            # Generar mensaje descriptivo de los cambios antes de comprobar disponibilidad
            prefijo_mc = self._generar_mensaje_cambios(cambios_mc) if cambios_mc else ""

            self.estado = "REVISANDO_DISPONIBILIDAD_MODIFICACION"
            resultado_disp = self._procesar_estados_mc("comprobar")
            if prefijo_mc:
                resultado_disp = f"{prefijo_mc} {resultado_disp}"
            return resultado_disp

        elif self.estado == "REVISANDO_DISPONIBILIDAD_MODIFICACION":
            f_actual = self.nuevos_datos_mc["fecha"] or datetime.strptime(self.reserva_mc['fecha'], "%Y-%m-%d").strftime("%d/%m/%Y")
            h_actual = self.nuevos_datos_mc["hora"] or self.reserva_mc["hora"]
            p_actual = self.nuevos_datos_mc["personas"] or self.reserva_mc["personas"]
            
            f_iso = self.servicio.normalizar_fecha(f_actual)

            if booking_notice_minutes():
                check = self.servicio.consultar_disponibilidad_reservas(
                    f_iso, h_actual, p_actual, ubicacion_id=self.reserva_mc.get("ubicacion_id"),
                    exclude_reserva_id=self.reserva_mc["id"], origen="asistente_textual",
                )
                if check.get("reason") == "antelacion_insuficiente":
                    self.estado = "RECOPILANDO_DATOS_MODIFICACION"
                    return self._mensaje_antelacion(check)

            mesas = self.servicio.encontrar_combinacion_mesas_disponibles(
                f_iso, h_actual, p_actual, exclude_reserva_id=self.reserva_mc["id"]
            )

            if mesas:
                self.estado = "CONFIRMANDO_MODIFICACION"
                return f"Perfecto, hay disponibilidad. ¿Confirmas cambiar la reserva al día {f_actual} a las {h_actual} para {p_actual} personas?"
            else:
                self.estado = "RECOPILANDO_DATOS_MODIFICACION"
                self.nuevos_datos_mc["hora"] = None
                return f"Lo siento, no hay disponibilidad para el {f_actual} a las {h_actual}. ¿Te vendría bien otra hora?"

        elif self.estado == "CONFIRMANDO_MODIFICACION":
            msg_l = (mensaje or "").lower().strip()
            palabras_negacion = ["no", "cambiar", "cancelar", "otra", "volver", "mal"]
            if any(p in msg_l for p in palabras_negacion):
                self.estado = "RECOPILANDO_DATOS_MODIFICACION"
                return "¿Qué datos prefieres modificar entonces?"
            else:
                f_actual = self.nuevos_datos_mc["fecha"] or datetime.strptime(self.reserva_mc['fecha'], "%Y-%m-%d").strftime("%d/%m/%Y")
                h_actual = self.nuevos_datos_mc["hora"] or self.reserva_mc["hora"]
                p_actual = self.nuevos_datos_mc["personas"] or self.reserva_mc["personas"]
                f_iso = self.servicio.normalizar_fecha(f_actual)
                nuevo_codigo = self._generar_codigo_confirmacion()
                
                resultado_modificacion = self.servicio.modificar_reserva_confirmada(
                    self.reserva_mc["id"], f_iso, h_actual, p_actual, nuevo_codigo
                )
                if isinstance(resultado_modificacion, dict) and resultado_modificacion.get("reason") == "antelacion_insuficiente":
                    self.estado = "RECOPILANDO_DATOS_MODIFICACION"
                    return self._mensaje_antelacion(resultado_modificacion)
                if isinstance(resultado_modificacion, dict):
                    exito = bool(resultado_modificacion.get("ok"))
                    nuevo_codigo = resultado_modificacion.get("codigo_confirmacion") or nuevo_codigo
                else:
                    exito = False
                if exito:
                    from alchify.messaging.service import enviar_comprobante_reserva_async
                    resultado_envio = enviar_comprobante_reserva_async(
                        nombre=self.reserva_mc["nombre"],
                        fecha=f_actual,
                        hora=h_actual,
                        personas=p_actual,
                        telefono=self.reserva_mc["telefono"],
                        codigo_confirmacion=nuevo_codigo,
                        observaciones=self.reserva_mc.get("observaciones"),
                        ubicacion=next(
                            (
                                ubicacion["nombre"]
                                for ubicacion in _locations()
                                if ubicacion["id"] == self.reserva_mc.get("ubicacion_id")
                            ),
                            self.reserva_mc.get("ubicacion_id", ""),
                        ),
                    )
                    self.reset()
                    self.ultimo_codigo_confirmacion = nuevo_codigo
                    self.ultima_accion = "MODIFICACION_CONFIRMADA"
                    aviso = ""
                    if resultado_envio.get("ok"):
                        msg_envio = "WhatsApp" if resultado_envio["channel"] == "whatsapp" else "SMS"
                        aviso = f" Te hemos enviado un resguardo por {msg_envio} con el nuevo código {nuevo_codigo}."
                    return f"Modificación confirmada con éxito.{aviso} Te esperamos el {f_actual} a las {h_actual}. ¡Hasta pronto!"
                else:
                    self.reset()
                    return "Ha ocurrido un error al modificar la reserva. Por favor inténtalo más tarde."

        return None

    def _generar_codigo_confirmacion(self, longitud=6):
        return "".join(secrets.choice(string.digits) for _ in range(longitud))

    def _extraer_codigo_confirmacion(self, mensaje):
        msg = (mensaje or "").strip()
        # Eliminar espacios entre dígitos (ej: "5 0 5 3 0 8" -> "505308").
        msg = re.sub(r'(?<=\d)\s+(?=\d)', '', msg)
        match = re.search(r"\b\d{6}\b", msg)
        if match:
            return match.group(0)
        return None

    def extraer_datos(self, mensaje, estado_actual):
        msg_original = mensaje.strip()
        msg = msg_original.lower().strip()

        if self.detectar_intencion(msg):
            self.reserva_en_curso = True

        datos_previos = self.datos.copy()

        self._extraer_fecha_regex(msg, estado_actual)
        self._extraer_hora_regex(msg, estado_actual)
        self._extraer_personas_regex(msg, estado_actual)
        self._extraer_ubicacion_regex(msg, estado_actual)
        self._extraer_telefono_regex(msg)
        self._extraer_nombre_regex(msg_original, estado_actual)

        if self._deberia_usar_llm_extractor(datos_previos=datos_previos):
            extraidos = self._extraer_datos_con_llm(msg_original, estado_actual)
            
            if extraidos and extraidos.get("intencion_reserva") is False:
                self.interrupcion_detectada = True
            
            # Prioridad Regex: Si regex actualizó un campo en este turno, descartamos lo que diga el LLM
            if extraidos:
                for campo in ["fecha", "hora", "personas", "ubicacion", "nombre", "telefono"]:
                    if self.datos.get(campo) != datos_previos.get(campo):
                        extraidos[campo] = None
                        
            self._fusionar_datos_extraidos(extraidos)

        if (
            self.datos["fecha"]
            or self.datos["hora"]
            or self.datos["personas"]
            or self.datos["ubicacion"]
            or self.datos["nombre"]
            or self.datos["telefono"]
        ):
            self.reserva_en_curso = True
            if self.detectar_intencion(msg):
                self.reserva_en_curso = True

    def _deberia_usar_llm_extractor(self, datos_previos=None):
        if not self.llm_client:
            return False

        # Caso 1: Si el estado es INACTIVO y los regex no cambiaron nada,
        # el usuario solo expresó intención (ej. "quiero reservar").
        # El LLM devolvería todo null — llamada innecesaria.
        if self.estado == "INACTIVO" and not self.reserva_en_curso:
            return False

        # Caso 2: Si el estado es INACTIVO y los regex tampoco extrajeron datos
        # nuevos en este turno, el LLM no puede añadir nada.
        if datos_previos is not None and self.estado == "INACTIVO":
            hay_datos_nuevos = any(
                self.datos.get(c) != datos_previos.get(c)
                for c in ["fecha", "hora", "personas", "ubicacion", "nombre", "telefono"]
            )
            if not hay_datos_nuevos:
                return False

        return True

    def _extraer_datos_con_llm(self, mensaje, estado_actual):
        ahora = datetime.now(ZoneInfo(get_restaurant_config().timezone))
        hoy = ahora.strftime("%d/%m/%Y")
        nombres_dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        nombre_hoy = nombres_dias[ahora.weekday()]

        system_prompt = f"""
Eres un asistente experto en comprensión de lenguaje natural para un sistema de reservas de restaurante.

Tu única tarea es analizar el último mensaje del cliente y extraer CUALQUIER dato relevante para la reserva.
Devuelve SOLO un JSON válido con este esquema:

{{
  "intencion_reserva": true o false o null,
  "fecha": "dd/mm/yyyy" o null,
  "hora": "HH:MM" o null,
  "personas": numero o null,
  "ubicacion": una de las ubicaciones configuradas o null,
  "nombre": "texto" o null,
  "telefono": "9 digitos" o null,
  "observaciones": "petición adicional del cliente" o null
}}

Reglas CRÍTICAS:
1. Extrae ÚNICAMENTE los datos que el cliente menciona o corrige en su último mensaje.
2. Si un dato no se menciona explícitamente en este mensaje, su valor DEBE ser null (NO repitas los datos ya capturados a menos que el cliente los confirme o repita).
3. Interpreta fechas relativas respecto a hoy ({hoy}, que es {nombre_hoy}). Ejemplo: "hoy", "mañana", "el próximo viernes", "el sábado".
4. Las horas deben ir en formato 24h (HH:MM). Interpreta el contexto (ej. "a las 8" para cenar -> "20:00").
5. "personas" debe ser un número entero. (ej. "para cuatro" -> 4).
6. Si menciona su nombre o un teléfono, extráelos. El teléfono siempre como 9 dígitos sin espacios.
7. Devuelve SOLO el bloque JSON, sin texto adicional.
8. IMPORTANTE: Si el usuario hace una pregunta que NO aporta datos para la reserva (por ejemplo, pregunta por la carta, horarios o dudas del local), DEBES establecer "intencion_reserva" a false.
"""

        user_prompt = f"""
Estado actual: {estado_actual}
Datos ya capturados:
- fecha: {self.datos["fecha"]}
- hora: {self.datos["hora"]}
- personas: {self.datos["personas"]}
- ubicacion: {self.datos["ubicacion"]}
- nombre: {self.datos["nombre"]}
- telefono: {self.datos["telefono"]}
- observaciones: {self.datos.get("observaciones")}

Mensaje del cliente:
{mensaje}
"""

        contenido = ""
        try:
            contenido = generar_respuesta(
                self.llm_client,
                [
                    {"role": "system", "content": system_prompt.strip()},
                    {"role": "user", "content": user_prompt.strip()},
                ],
                model=Config.GEMINI_MODEL,
                temperature=0,
                max_tokens=800,
            ).strip()
            contenido = self._limpiar_json_llm(contenido)
            data = json.loads(contenido)

            if not isinstance(data, dict):
                if Config.DEBUG_RESERVAS:
                    print(f"  [EXTRACTOR] LLM devolvió un tipo inesperado: {type(data)}")
                return {}

            if Config.DEBUG_RESERVAS:
                intencion = data.get("intencion_reserva", "?")
                fecha = data.get("fecha")
                hora = data.get("hora")
                personas = data.get("personas")
                ubicacion = data.get("ubicacion")
                nombre = data.get("nombre")
                telefono = data.get("telefono")
                print(
                    f"  [EXTRACTOR] LLM -> intent={intencion} | "
                    f"fecha={fecha} hora={hora} personas={personas} "
                    f"ubicacion={ubicacion} nombre={nombre} tel={telefono}"
                )

            return data

        except Exception as e:
            if Config.DEBUG_RESERVAS:
                print(f"  [EXTRACTOR] Error al parsear JSON del LLM: {e}")
                if contenido:
                    print(f"  [EXTRACTOR] Contenido recibido: {repr(contenido[:200])}")
            return {}

    def _limpiar_json_llm(self, contenido):
        contenido = contenido.strip()

        if contenido.startswith("```"):
            contenido = re.sub(r"^```(?:json)?", "", contenido.strip(), flags=re.IGNORECASE).strip()
            contenido = re.sub(r"```$", "", contenido.strip()).strip()

        inicio = contenido.find("{")
        fin = contenido.rfind("}")
        if inicio != -1 and fin != -1 and fin > inicio:
            contenido = contenido[inicio:fin + 1]

        return contenido

    def _fusionar_datos_extraidos(self, extraidos):
        if not extraidos:
            return

        if extraidos.get("intencion_reserva") is True:
            self.reserva_en_curso = True

        nueva_fecha = self._normalizar_fecha_extraida(extraidos.get("fecha"))
        nueva_hora = self._normalizar_hora_extraida(extraidos.get("hora"))
        nuevas_personas = self._normalizar_personas_extraidas(extraidos.get("personas"))
        nueva_ubicacion = self._normalizar_ubicacion_extraida(extraidos.get("ubicacion"))
        nuevo_nombre = self._normalizar_nombre_extraido(extraidos.get("nombre"))
        nuevo_telefono = self._normalizar_telefono_extraido(extraidos.get("telefono"))
        nuevas_observaciones = str(extraidos.get("observaciones") or "").strip() or None

        if nueva_fecha and nueva_fecha != self.datos["fecha"]:
            self.datos["fecha"] = nueva_fecha
            self._reset_disponibilidad()

        if nueva_hora and nueva_hora != self.datos["hora"]:
            self.datos["hora"] = nueva_hora
            self._reset_disponibilidad()

        if nuevas_personas and nuevas_personas != self.datos["personas"]:
            self.datos["personas"] = nuevas_personas
            self._reset_disponibilidad()

        if nueva_ubicacion and nueva_ubicacion != self.datos["ubicacion"]:
            self.datos["ubicacion"] = nueva_ubicacion
            self._reset_disponibilidad()

        if nuevo_nombre and nuevo_nombre != self.datos["nombre"]:
            self.datos["nombre"] = nuevo_nombre

        if nuevo_telefono and nuevo_telefono != self.datos["telefono"]:
            self.datos["telefono"] = nuevo_telefono

        if nuevas_observaciones:
            self.datos["observaciones"] = nuevas_observaciones[:1000]

    def _normalizar_fecha_extraida(self, fecha):
        if not fecha or not isinstance(fecha, str):
            return None

        fecha = fecha.strip()

        for formato in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(fecha, formato)
                return dt.strftime("%d/%m/%Y")
            except ValueError:
                continue

        return None

    def _normalizar_hora_extraida(self, hora):
        if not hora or not isinstance(hora, str):
            return None

        hora = hora.strip()
        match = re.fullmatch(r"(\d{1,2}):(\d{2})", hora)
        if not match:
            return None

        h = int(match.group(1))
        m = int(match.group(2))

        if h > 23 or m > 59:
            return None

        return f"{h:02d}:{m:02d}"

    def _normalizar_personas_extraidas(self, personas):
        if personas is None:
            return None

        try:
            valor = int(personas)
            if valor <= 0:
                return None
            return valor
        except Exception:
            return None

    def _normalizar_nombre_extraido(self, nombre):
        if not nombre or not isinstance(nombre, str):
            return None

        nombre = self._limpiar_nombre(nombre)
        return nombre

    def _normalizar_telefono_extraido(self, telefono):
        if not telefono:
            return None

        telefono = re.sub(r"\D", "", str(telefono))
        if len(telefono) == 9:
            return telefono

        return None

    def _extraer_fecha_regex(self, msg, estado_actual=None):
        dias_semana = {
            "lunes": 0,
            "martes": 1,
            "miercoles": 2,
            "miércoles": 2,
            "jueves": 3,
            "viernes": 4,
            "sabado": 5,
            "sábado": 5,
            "domingo": 6
        }
        meses = {
            "enero": 1,
            "ene": 1,
            "febrero": 2,
            "feb": 2,
            "marzo": 3,
            "mar": 3,
            "abril": 4,
            "abr": 4,
            "mayo": 5,
            "may": 5,
            "junio": 6,
            "jun": 6,
            "julio": 7,
            "jul": 7,
            "agosto": 8,
            "ago": 8,
            "septiembre": 9,
            "setiembre": 9,
            "sep": 9,
            "sept": 9,
            "octubre": 10,
            "oct": 10,
            "noviembre": 11,
            "nov": 11,
            "diciembre": 12,
            "dic": 12,
        }
        hoy = datetime.now(ZoneInfo(get_restaurant_config().timezone))

        # CASO: "lunes que viene", "martes que viene", etc.
        for nombre_dia, num_dia in dias_semana.items():
            if (
                f"proximo {nombre_dia}" in msg or
                f"próximo {nombre_dia}" in msg or
                f"{nombre_dia} que viene" in msg
            ):
                dias_hasta = (num_dia - hoy.weekday()) % 7
                dias_hasta += 7  # SIEMPRE siguiente semana

                fecha = hoy + timedelta(days=dias_hasta)
                self.datos["fecha"] = fecha.strftime("%d/%m/%Y")

                if Config.DEBUG_RESERVAS:
                    print("DEBUG DETECTADO PROXIMO DIA:", self.datos["fecha"])
                return

        # CASO: día suelto "miercoles" o "el miercoles"
        for nombre_dia, num_dia in dias_semana.items():
            if re.search(rf"\b(?:el\s+)?{re.escape(nombre_dia)}\b", msg):
                dias_hasta = (num_dia - hoy.weekday()) % 7
                fecha = hoy + timedelta(days=dias_hasta)
                self.datos["fecha"] = fecha.strftime("%d/%m/%Y")

                if Config.DEBUG_RESERVAS:
                    print("DEBUG DETECTADO DIA:", self.datos["fecha"])
                return

        if "hoy" in msg:
            self.datos["fecha"] = hoy.strftime("%d/%m/%Y")
            return

        if "mañana" in msg or "manana" in msg:
            self.datos["fecha"] = (hoy + timedelta(days=1)).strftime("%d/%m/%Y")
            return

        patron_dia_proximo_mes = re.search(
            r"\b(?:el\s+)?(?:(?:dia|día)\s+)?(\d{1,2})\s*(?:de|del)?\s*(?:(?:proximo|próximo)\s+mes|mes\s+que\s+viene)\b",
            msg,
        )
        if patron_dia_proximo_mes:
            dia = int(patron_dia_proximo_mes.group(1))
            mes = hoy.month + 1
            anio = hoy.year
            if mes > 12:
                mes = 1
                anio += 1

            try:
                fecha = datetime(anio, mes, dia)
                fecha_formateada = fecha.strftime("%d/%m/%Y")
                if fecha_formateada != self.datos["fecha"]:
                    self.datos["fecha"] = fecha_formateada
                    self._reset_disponibilidad()
                return
            except ValueError:
                pass

        patron_dia_que_viene = re.search(
            r"\b(?:el\s+)?(?:(?:dia|día)\s+)?(\d{1,2})\s+que\s+viene\b",
            msg,
        )
        if patron_dia_que_viene:
            dia = int(patron_dia_que_viene.group(1))
            offset_inicial = 0 if dia > hoy.day else 1

            for offset in range(offset_inicial, 13):
                mes = hoy.month + offset
                anio = hoy.year + ((mes - 1) // 12)
                mes = ((mes - 1) % 12) + 1

                try:
                    fecha = datetime(anio, mes, dia)
                    fecha_formateada = fecha.strftime("%d/%m/%Y")
                    if fecha_formateada != self.datos["fecha"]:
                        self.datos["fecha"] = fecha_formateada
                        self._reset_disponibilidad()
                    return
                except ValueError:
                    continue

        if estado_actual == "PIDIENDO_FECHA":
            patron_dia_solo = re.fullmatch(
                r"(?:el\s+)?(?:(?:dia|día)\s+)?(\d{1,2})",
                msg,
            )
            if patron_dia_solo:
                dia = int(patron_dia_solo.group(1))
                offset_inicial = 0 if dia >= hoy.day else 1

                for offset in range(offset_inicial, 13):
                    mes = hoy.month + offset
                    anio = hoy.year + ((mes - 1) // 12)
                    mes = ((mes - 1) % 12) + 1

                    try:
                        fecha = datetime(anio, mes, dia)
                        fecha_formateada = fecha.strftime("%d/%m/%Y")
                        if fecha_formateada != self.datos["fecha"]:
                            self.datos["fecha"] = fecha_formateada
                            self._reset_disponibilidad()
                        return
                    except ValueError:
                        continue

        patron_dia_mes_texto = re.search(
            r"\b(?:el\s+)?(\d{1,2})(?:\s*(?:de|del)\s*|\s+)([a-záéíóúñ]+)(?:\s+(?:de|del)?\s*(\d{2,4}))?\b",
            msg,
        )
        if patron_dia_mes_texto:
            dia = int(patron_dia_mes_texto.group(1))
            mes_txt = patron_dia_mes_texto.group(2)
            anio_txt = patron_dia_mes_texto.group(3)

            if mes_txt in meses:
                mes = meses[mes_txt]
                anio = hoy.year
                if anio_txt:
                    anio = int(anio_txt)
                    if anio < 100:
                        anio += 2000

                try:
                    fecha = datetime(anio, mes, dia)
                    if not anio_txt and fecha.date() < hoy.date():
                        fecha = datetime(anio + 1, mes, dia)

                    fecha_formateada = fecha.strftime("%d/%m/%Y")
                    if fecha_formateada != self.datos["fecha"]:
                        self.datos["fecha"] = fecha_formateada
                        self._reset_disponibilidad()
                    return
                except ValueError:
                    pass

        patron_mes_dia_texto = re.search(
            r"\b([a-záéíóúñ]+)\s+(\d{1,2})(?:\s+(?:de|del)?\s*(\d{2,4}))?\b",
            msg,
        )
        if patron_mes_dia_texto:
            mes_txt = patron_mes_dia_texto.group(1)
            dia = int(patron_mes_dia_texto.group(2))
            anio_txt = patron_mes_dia_texto.group(3)

            if mes_txt in meses:
                mes = meses[mes_txt]
                anio = hoy.year
                if anio_txt:
                    anio = int(anio_txt)
                    if anio < 100:
                        anio += 2000

                try:
                    fecha = datetime(anio, mes, dia)
                    if not anio_txt and fecha.date() < hoy.date():
                        fecha = datetime(anio + 1, mes, dia)

                    fecha_formateada = fecha.strftime("%d/%m/%Y")
                    if fecha_formateada != self.datos["fecha"]:
                        self.datos["fecha"] = fecha_formateada
                        self._reset_disponibilidad()
                    return
                except ValueError:
                    pass

        match_completa = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", msg)
        if match_completa:
            dia = int(match_completa.group(1))
            mes = int(match_completa.group(2))
            anio = int(match_completa.group(3))

            if anio < 100:
                anio += 2000

            try:
                fecha = datetime(anio, mes, dia)
                fecha_formateada = fecha.strftime("%d/%m/%Y")
                if fecha_formateada != self.datos["fecha"]:
                    self.datos["fecha"] = fecha_formateada
                    self._reset_disponibilidad()
                return
            except ValueError:
                pass

        match_dia_mes = re.search(r"\b(\d{1,2})[/-](\d{1,2})\b", msg)
        if match_dia_mes:
            dia = int(match_dia_mes.group(1))
            mes = int(match_dia_mes.group(2))
            anio = hoy.year

            try:
                fecha = datetime(anio, mes, dia)
                if fecha.date() < hoy.date():
                    fecha = datetime(anio + 1, mes, dia)

                fecha_formateada = fecha.strftime("%d/%m/%Y")
                if fecha_formateada != self.datos["fecha"]:
                    self.datos["fecha"] = fecha_formateada
                    self._reset_disponibilidad()

            except ValueError:
                pass

    def _extraer_hora_regex(self, msg, estado_actual):
        # Mapeo de horas escritas en español a su valor numérico
        _HORAS_TEXTO = {
            "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
            "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
            "once": 11, "doce": 12,
        }
        _MINUTOS_TEXTO = {
            "en punto": 0, "y cinco": 5, "y diez": 10, "y cuarto": 15,
            "y veinte": 20, "y veinticinco": 25, "y media": 30,
            "y treinta y cinco": 35, "y treinta": 30,
            "menos veinticinco": 35, "menos veinte": 40,
            "menos cuarto": 45, "menos diez": 50, "menos cinco": 55,
        }

        def normalizar_hora_restaurante(h_int, m_int, texto_original):
            """
            Interpreta la hora según contexto de restaurante:
            - Si se indica explícitamente mañana/am, mantiene formato AM.
            - Si se indica tarde/noche/pm, convierte a PM.
            - Sin contexto explícito, por defecto interpreta horas < 12 como PM.
            """
            if h_int > 23 or m_int > 59:
                return None

            texto = texto_original.lower()
            es_am = (
                "de la mañana" in texto
                or re.search(r"\ba\.?m\.?\b", texto) is not None
            )
            es_pm = (
                "de la tarde" in texto
                or "de la noche" in texto
                or "de la cena" in texto
                or re.search(r"\bp\.?m\.?\b", texto) is not None
            )

            if es_am and not es_pm:
                if h_int == 12:
                    h_int = 0
            elif es_pm:
                if h_int < 12:
                    h_int += 12
            else:
                # Comportamiento por defecto del asistente: horario de restaurante (PM).
                if h_int < 12:
                    h_int += 12

            return f"{h_int:02d}:{m_int:02d}"

        def _aplicar_hora(h_int, m_int):
            nueva_hora = normalizar_hora_restaurante(h_int, m_int, msg)
            if nueva_hora is None:
                return
            if nueva_hora != self.datos["hora"]:
                self.datos["hora"] = nueva_hora
                self._reset_disponibilidad()

        # --- 1. Horas con dígitos: "a las 2", "a la 1:30", "14:00" ---
        match_hora = re.search(
            r"(?:a las|a la|sobre las|sobre la|hora)\s*(\d{1,2})(?:[:h](\d{2}))?|\b(\d{1,2}):(\d{2})\b",
            msg
        )

        if match_hora:
            h = match_hora.group(1) or match_hora.group(3)
            m = match_hora.group(2) or match_hora.group(4) or "00"

            try:
                _aplicar_hora(int(h), int(m))
                return
            except ValueError:
                pass

        # --- 2. Horas escritas: "a la una y media", "a las dos", "a las tres y cuarto" ---
        patron_horas = "|".join(_HORAS_TEXTO.keys())
        match_texto = re.search(
            rf"(?:a las|a la|sobre las|sobre la)\s+({patron_horas})\b",
            msg, re.IGNORECASE
        )

        if match_texto:
            h_int = _HORAS_TEXTO.get(match_texto.group(1).lower())
            if h_int is not None:
                # Buscar minutos textuales después de la hora ("y media", "y cuarto", etc.)
                m_int = 0
                resto = msg[match_texto.end():]
                for texto_min, val_min in sorted(_MINUTOS_TEXTO.items(), key=lambda x: -len(x[0])):
                    if resto.strip().lower().startswith(texto_min):
                        m_int = val_min
                        break
                _aplicar_hora(h_int, m_int)
                return

        # --- 3. Solo un número suelto cuando el bot pregunta la hora ---
        if estado_actual == "PIDIENDO_HORA":
            solo_numero = re.search(r"^\s*(\d{1,2})(?:[:h](\d{2}))?\s*$", msg)
            if solo_numero:
                try:
                    _aplicar_hora(int(solo_numero.group(1)), int(solo_numero.group(2) or "00"))
                except ValueError:
                    return
                return

            # Solo palabra suelta: "una", "dos"
            solo_texto = re.search(rf"^\s*(?:la\s+)?({patron_horas})\b", msg, re.IGNORECASE)
            if solo_texto:
                h_int = _HORAS_TEXTO.get(solo_texto.group(1).lower())
                if h_int is not None:
                    m_int = 0
                    resto = msg[solo_texto.end():]
                    for texto_min, val_min in sorted(_MINUTOS_TEXTO.items(), key=lambda x: -len(x[0])):
                        if resto.strip().lower().startswith(texto_min):
                            m_int = val_min
                            break
                    _aplicar_hora(h_int, m_int)

    def _extraer_personas_regex(self, msg, estado_actual):
        numeros_texto = {
            "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
            "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
            "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
            "dieciseis": 16, "dieciséis": 16, "veinte": 20
        }
        
        def parsear_numero(val):
            if not val:
                return None
            if val.isdigit():
                return int(val)
            return numeros_texto.get(val.lower())

        patron_num = r"(\d+|un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieciseis|dieciséis|veinte)"
        
        match_personas = re.search(
            rf"\b(?:mesa\s+para|para|somos|seremos|ser[ií]amos)\s+{patron_num}(?:\s+(?:personas?|comensales))?\b|\b{patron_num}\s*(?:personas?|comensales)\b",
            msg,
            re.IGNORECASE
        )

        if match_personas:
            valor = match_personas.group(1) or match_personas.group(2)
            nuevas_personas = parsear_numero(valor)
            if nuevas_personas and nuevas_personas != self.datos["personas"]:
                self.datos["personas"] = nuevas_personas
                self._reset_disponibilidad()
            return

        if estado_actual == "PIDIENDO_PERSONAS":
            solo_numero = re.search(rf"^\s*{patron_num}[.,]?\s*$", msg, re.IGNORECASE)
            if solo_numero:
                nuevas_personas = parsear_numero(solo_numero.group(1))
                if nuevas_personas and nuevas_personas != self.datos["personas"]:
                    self.datos["personas"] = nuevas_personas
                    self._reset_disponibilidad()
                return

        if estado_actual in ["PIDIENDO_PERSONAS", "PIDIENDO_HORA"]:
            solo_para_numero = re.search(rf"^\s*para\s+{patron_num}[.,]?\s*$", msg, re.IGNORECASE)
            if solo_para_numero:
                nuevas_personas = parsear_numero(solo_para_numero.group(1))
                if nuevas_personas and nuevas_personas != self.datos["personas"]:
                    self.datos["personas"] = nuevas_personas
                    self._reset_disponibilidad()

    def _normalizar_ubicacion_extraida(self, ubicacion):
        if not ubicacion or not isinstance(ubicacion, str):
            return None
        
        ubi_limpio = ubicacion.lower().strip()
        for ub in _locations():
            if ub["id"] == ubi_limpio or ub["nombre"].lower() == ubi_limpio:
                return ub["id"]
        return None

    def _extraer_ubicacion_regex(self, msg, estado_actual):
        msg_lower = msg.lower()
        for ub in _locations():
            nombre = ub["nombre"].lower()
            if re.search(rf"\b{re.escape(nombre)}\b", msg_lower):
                if self.datos["ubicacion"] != ub["id"]:
                    self.datos["ubicacion"] = ub["id"]
                    self._reset_disponibilidad()
                return

    def _extraer_telefono_regex(self, msg):
        match_telefono = re.search(r"(?<!\d)(\d(?:[\s\-]?\d){8,})(?!\d)", msg)
        if not match_telefono:
            return

        telefono = re.sub(r"[\s\-]", "", match_telefono.group(1))
        if len(telefono) == 9:
            self.datos["telefono"] = telefono

    def _extraer_nombre_regex(self, mensaje_original, estado_actual):
        msg = mensaje_original.strip()
        msg_lower = msg.lower()

        patrones = [
            r"\bme llamo\s+([A-Za-zÁÉÍÓÚáéíóúÑñ ]{2,50})\b",
            r"\bmi nombre es\s+([A-Za-zÁÉÍÓÚáéíóúÑñ ]{2,50})\b",
            r"\bsoy\s+([A-Za-zÁÉÍÓÚáéíóúÑñ ]{2,50})\b",
            r"\ba nombre de\s+([A-Za-zÁÉÍÓÚáéíóúÑñ ]{2,50})\b",
            r"\bnombre\s*[:\-]?\s*([A-Za-zÁÉÍÓÚáéíóúÑñ ]{2,50})\b"
        ]

        for patron in patrones:
            match = re.search(patron, msg, re.IGNORECASE)
            if match:
                nombre = self._limpiar_nombre(match.group(1))
                if nombre:
                    self.datos["nombre"] = nombre
                    return

        if estado_actual == "PIDIENDO_NOMBRE":
            if self._parece_nombre_simple(msg_lower):
                nombre = self._limpiar_nombre(msg)
                if nombre:
                    self.datos["nombre"] = nombre

    def _parece_nombre_simple(self, msg):
        respuestas_invalidas = {
            "si", "sí", "no", "vale", "ok", "de acuerdo", "perfecto", "bien"
        }

        if msg in respuestas_invalidas:
            return False

        if any(char.isdigit() for char in msg):
            return False

        palabras = msg.split()
        if len(palabras) == 0 or len(palabras) > 3:
            return False

        return all(re.fullmatch(r"[a-záéíóúñ]+", palabra, re.IGNORECASE) for palabra in palabras)

    def _limpiar_nombre(self, nombre):
        nombre = nombre.strip()
        nombre = re.split(
            r"\b(?:telefono|teléfono|tel|para|personas|persona|comensales?)\b",
            nombre,
            maxsplit=1,
            flags=re.IGNORECASE
        )[0]
        nombre = re.sub(r"\s+", " ", nombre).strip()

        if not nombre:
            return None

        palabras = nombre.split()
        if len(palabras) > 3:
            return None

        return nombre.title()

    def _reset_disponibilidad(self):
        self.datos["mesa_pks"] = []
        self.disponibilidad_comprobada = False
        self.alternativas = []

    def actualizar_estado(self):
        if not self.reserva_en_curso:
            self.estado = "INACTIVO"
            self.ultima_accion = "SIN_RESERVA"
            return

        if not self.datos["fecha"]:
            self.estado = "PIDIENDO_FECHA"
            self.ultima_accion = "PEDIR_FECHA"
        elif not self.datos["hora"]:
            self.estado = "PIDIENDO_HORA"
            self.ultima_accion = "PEDIR_HORA"
        elif not self.datos["personas"]:
            self.estado = "PIDIENDO_PERSONAS"
            self.ultima_accion = "PEDIR_PERSONAS"
        elif not self.datos["ubicacion"]:
            self.estado = "PIDIENDO_UBICACION"
            self.ultima_accion = "PEDIR_UBICACION"
        elif not self.disponibilidad_comprobada:
            self.estado = "COMPROBANDO_DISPONIBILIDAD"
            self.ultima_accion = "COMPROBAR_DISPONIBILIDAD"
        elif not requires_restaurant_confirmation("asistente_textual") and not self.datos["mesa_pks"]:
            self.estado = "OFRECIENDO_ALTERNATIVAS"
            self.ultima_accion = "OFRECER_ALTERNATIVAS"
        elif not self.datos["nombre"]:
            self.estado = "PIDIENDO_NOMBRE"
            self.ultima_accion = "PEDIR_NOMBRE"
        elif not self.datos["telefono"]:
            self.estado = "PIDIENDO_TELEFONO"
            self.ultima_accion = "PEDIR_TELEFONO"
        elif not getattr(self, "datos_confirmados_por_usuario", False):
            self.estado = "CONFIRMANDO_DATOS"
            self.ultima_accion = "PEDIR_CONFIRMACION_DATOS"
        else:
            self.estado = "LISTO"
            self.ultima_accion = "GUARDAR_RESERVA"

    def comprobar_disponibilidad(self):
        self.bloqueo_antelacion = None
        if not self.datos["fecha"] or not self.datos["hora"] or not self.datos["personas"] or not self.datos["ubicacion"]:
            return

        if requires_restaurant_confirmation("asistente_textual"):
            self.disponibilidad_comprobada = True
            self.datos["mesa_pks"] = []
            self.alternativas = []
            return

        if booking_notice_minutes():
            check = self.servicio.consultar_disponibilidad_reservas(
                self.servicio.normalizar_fecha(self.datos["fecha"]), self.datos["hora"],
                self.datos["personas"], ubicacion_id=self.datos["ubicacion"], origen="asistente_textual",
            )
            if check.get("reason") == "antelacion_insuficiente":
                self.bloqueo_antelacion = check
                self.disponibilidad_comprobada = True
                self.datos["mesa_pks"] = []
                self.alternativas = check.get("alternatives", [])
                return

        mesas = self.servicio.encontrar_combinacion_mesas_disponibles(
            self.servicio.normalizar_fecha(self.datos["fecha"]),
            self.datos["hora"],
            self.datos["personas"],
            ubicacion_id=self.datos["ubicacion"]
        )

        self.disponibilidad_comprobada = True

        if mesas:
            self.datos["mesa_pks"] = [mesa["pk"] for mesa in mesas]
            self.alternativas = []
        else:
            self.datos["mesa_pks"] = []
            
            # Buscar alternativas cross-ubicacion primero
            otras_mesas = []
            otras_ubicaciones = [u for u in _locations() if u["id"] != self.datos["ubicacion"]]
            for u in otras_ubicaciones:
                otras_mesas_ub = self.servicio.encontrar_combinacion_mesas_disponibles(
                    self.servicio.normalizar_fecha(self.datos["fecha"]),
                    self.datos["hora"],
                    self.datos["personas"],
                    ubicacion_id=u["id"]
                )
                if otras_mesas_ub:
                    self.alternativas.append(f"Misma hora en {u['nombre']}")
            
            if not self.alternativas:
                raw_alternativas = self.servicio.buscar_huecos_alternativos(
                    self.servicio.normalizar_fecha(self.datos["fecha"]),
                    self.datos["hora"],
                    self.datos["personas"],
                    ubicacion_id=self.datos["ubicacion"]
                )
                # Filtrar solo las que están en horario de cocina
                self.alternativas = [h for h in raw_alternativas if self.es_hora_en_horario_cocina(h)]

    @staticmethod
    def _mensaje_antelacion(result):
        message = f"No puedo confirmarte automáticamente la reserva para las {result['hora']}."
        alternatives = result.get("alternatives", result.get("alternativas", []))
        if alternatives:
            message += f" Tenemos sitio a las {', '.join(alternatives)}. ¿Te encaja alguna?"
        return message + " Si necesitas mantener la hora solicitada, contacta directamente con el restaurante."

    def generar_respuesta_controlada(self):
        if self.estado == "PIDIENDO_FECHA":
            return "¿Para qué día sería la reserva?"

        if self.estado == "PIDIENDO_HORA":
            return "¿Para qué hora sería la reserva?"

        if self.estado == "PIDIENDO_PERSONAS":
            return "¿Para cuántas personas sería la reserva?"

        if self.estado == "PIDIENDO_UBICACION":
            opciones = " o ".join([u["nombre"] for u in _locations()])
            return f"¿Dónde prefieres sentarte? Tenemos {opciones}."

        if self.estado == "PIDIENDO_NOMBRE":
            return "¿A nombre de quién hacemos la reserva?"

        if self.estado == "PIDIENDO_TELEFONO":
            return "¿Me facilitas un teléfono de contacto?"

        if self.estado == "CONFIRMANDO_DATOS":
            nombre_ubicacion = next((u["nombre"] for u in _locations() if u["id"] == self.datos["ubicacion"]), self.datos["ubicacion"])
            return (
                f"Por favor, revisa tus datos:\n"
                f"- Fecha: {self.datos['fecha']}\n"
                f"- Hora: {self.datos['hora']}\n"
                f"- Personas: {self.datos['personas']}\n"
                f"- Ubicación: {nombre_ubicacion}\n"
                f"- Nombre: {self.datos['nombre']}\n"
                f"- Teléfono: {self.datos['telefono']}\n\n"
                "¿Son correctos o deseas cambiar alguno? Responde SÍ para confirmar o dime qué deseas modificar."
            )

        if self.estado == "OFRECIENDO_ALTERNATIVAS":
            if self.bloqueo_antelacion:
                return self._mensaje_antelacion(self.bloqueo_antelacion)
            if self.alternativas:
                alternativas_txt = ", ".join(self.alternativas)
                return (
                    f"Lo siento, no tenemos disponibilidad a las {self.datos['hora']}. "
                    f"Puedo ofrecerte estas alternativas: {alternativas_txt}. "
                    f"¿Te encaja alguna?"
                )

            return (
                f"Lo siento, no tenemos disponibilidad a las {self.datos['hora']} "
                f"y no he encontrado alternativas cercanas. "
                f"¿Prefieres probar otra hora?"
            )

        return "¿En qué puedo ayudarte con la reserva?"

    def obtener_contexto_para_llm(self):
        if not self.hay_flujo_reserva_activo():
            return ""

        return f"""
[SISTEMA - DATOS REALES]: {self.datos}
[SISTEMA - ESTADO]: {self.estado}
[SISTEMA - ACCION]: {self.ultima_accion}
[SISTEMA - MENSAJE]: {self.ultima_respuesta_sistema}
"""
