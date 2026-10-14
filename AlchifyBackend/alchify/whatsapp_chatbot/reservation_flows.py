"""Flujos de reserva que requieren validación y confirmación explícita."""
from __future__ import annotations
import secrets
from datetime import datetime, timezone
from alchify.config import Config
from alchify.reservations.policy import requires_restaurant_confirmation
from alchify.assistant_policy import grupo_supera_limite_asistente
from alchify.messaging.service import canal_para_cliente
from alchify.reservations.validators import normalizar_ubicacion, validar_fecha_hora_live, validar_fecha_live, validar_nombre_titular, validar_personas
from alchify.restaurant.runtime import get_restaurant_config
from .contracts import MAX_RESPONSE_LENGTH, PROPOSAL_TTL, _iso, _normalizar_telefono, normalizar_hora

class ReservationFlowsMixin:
    @staticmethod
    def _provider_location(value):
        if not value:
            return None
        if Config.ALCHIFY_MODE == "integrated":
            opaque = str(value).strip()
            return {"id": opaque, "nombre": opaque} if opaque else None
        return normalizar_ubicacion(value)

    def _check_provider_availability(
        self, fecha, hora, people, location_id, *, exclude_reservation_id=None,
    ):
        return self.reservations.consultar_disponibilidad_reservas(
            fecha, hora, people,
            exclude_reserva_id=exclude_reservation_id,
            ubicacion_id=location_id,
            origen="whatsapp",
        )

    @staticmethod
    def _large_group_message() -> str:
        """No inventar canales de contacto ausentes de la documentación."""
        return (
            "Para grupos de ese tamaño no puedo gestionar la reserva automáticamente. "
            "Contacta directamente con el restaurante para que puedan ayudarte."
        )

    @staticmethod
    def _booking_notice_message(result: dict) -> str:
        hour = result.get("hora") or "la hora solicitada"
        alternatives = result.get("alternatives", result.get("alternativas", []))
        message = f"No puedo confirmarte automáticamente la reserva para las {hour}."
        if alternatives:
            message += f" Tenemos sitio a las {', '.join(alternatives[:3])}. ¿Te encaja alguna de esas horas?"
        message += " Si necesitas mantener la hora solicitada, contacta directamente con el restaurante para consultarlo."
        return message

    def _prepare_cancel(self, reservation: dict, state: dict) -> str:
        self._clear_flow(state)
        state.update({
            "mode": "confirm_cancel",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "proposal": {
                "id": secrets.token_urlsafe(12),
                "operation": "cancel",
                "reservation_id": reservation["id"],
                "reservation_version": _iso(reservation.get("actualizado_en")),
            },
            "proposal_expires_at": (datetime.now(timezone.utc) + PROPOSAL_TTL).isoformat(),
        })
        return f"Voy a cancelar tu reserva del {self._reservation_summary(reservation, include_code=False)}. ¿Confirmas?"

    def _prepare_modify(self, reservation: dict, interpretation: dict, state: dict) -> str:
        changes = dict(state.get("changes") or {})
        if "hora" in changes:
            canonical_stored_time = normalizar_hora(changes["hora"])
            if canonical_stored_time:
                changes["hora"] = canonical_stored_time
            else:
                changes.pop("hora", None)
        slot_meta = dict(state.get("slot_meta") or {})
        evidence = dict(interpretation.get("slot_evidence") or {})
        field_map = {"date": "fecha", "time": "hora", "people": "personas", "location": "ubicacion"}
        for source, target in field_map.items():
            value = interpretation.get(source)
            if value is not None and str(value).strip():
                changes[target] = value
                slot_meta[target] = {
                    "raw": evidence.get(source),
                    "turn": state.get("_turn_index"),
                    "explicit": bool(evidence.get(source)),
                }

        if not changes:
            self._clear_flow(state)
            state.update({
                "mode": "collect_modify",
                "reservation_id": reservation["id"],
                "reservation_version": _iso(reservation.get("actualizado_en")),
                "changes": {},
                "slot_meta": slot_meta,
            })
            return "¿Qué quieres cambiar: la fecha, la hora, el número de personas o la ubicación?"

        self._clear_flow(state)
        state.update({
            "mode": "collect_modify",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "changes": changes,
            "slot_meta": slot_meta,
        })

        fecha = str(changes.get("fecha") or reservation["fecha"])
        hora = str(changes.get("hora") or reservation["hora"])
        ok_people, people = validar_personas(changes.get("personas", reservation["personas"]))
        if not ok_people:
            return str(people)
        if grupo_supera_limite_asistente(people):
            return self._large_group_message()
        ok_datetime, validated_time = self._validate_datetime(fecha, hora, interpretation.get("time_meridiem"))
        if not ok_datetime:
            return self._validation_message(validated_time)
        raw_location = changes.get("ubicacion", reservation.get("ubicacion_id"))
        location = self._provider_location(raw_location)
        if Config.ALCHIFY_MODE != "integrated" and not location:
            options = ", ".join(item["nombre"] for item in get_restaurant_config().locations)
            return f"Esa ubicación no existe. Puedes elegir: {options}."

        if (
            fecha == str(reservation["fecha"])
            and validated_time == str(reservation["hora"])
            and people == reservation["personas"]
            and str(location["id"] if location else "") == str(reservation.get("ubicacion_id") or "")
        ):
            return "Esos son ya los datos actuales de la reserva. ¿Qué dato quieres cambiar?"

        check = self._check_provider_availability(
            fecha, validated_time, people, location["id"] if location else None,
            exclude_reservation_id=reservation["id"],
        )
        if not check.get("available"):
            if check.get("reason") == "antelacion_insuficiente":
                return self._booking_notice_message(check)
            alternatives = check.get("alternatives") or []
            suffix = f" Horas alternativas: {', '.join(map(str, alternatives[:4]))}." if alternatives else ""
            return f"No hay disponibilidad para ese cambio.{suffix} Puedes indicarme otra hora o fecha."

        proposal = {
            "id": secrets.token_urlsafe(12),
            "operation": "modify",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "fecha": fecha,
            "hora": validated_time,
            "personas": people,
            "ubicacion_id": location["id"] if location else None,
            "ubicacion": location["nombre"] if location else None,
        }
        self._clear_flow(state)
        state.update({
            "mode": "confirm_modify",
            "reservation_id": reservation["id"],
            "reservation_version": _iso(reservation.get("actualizado_en")),
            "proposal": proposal,
            "proposal_expires_at": (datetime.now(timezone.utc) + PROPOSAL_TTL).isoformat(),
        })
        location_suffix = f"en {location['nombre']}" if location else "sin zona asignada"
        return (
            f"Voy a modificar la reserva {reservation['codigo_confirmacion']} "
            f"({reservation['fecha']} a las {reservation['hora']}, {reservation['personas']} personas "
            f"en {self._location_name(reservation['ubicacion_id'])}).\n\n"
            f"El cambio quedaría para el {fecha} a las {validated_time}, {people} personas "
            f"{location_suffix}. ¿Confirmas?"
        )

    @staticmethod
    def _validation_message(value) -> str:
        # Los mensajes de dominio pueden provenir de adaptadores antiguos.
        # No dejar que instrucciones internas o trazas lleguen a WhatsApp.
        message = str(value).removeprefix("Error: ")
        forbidden = ("consulta tu contexto", "llm", "prompt", "stack", "traceback", "variable")
        if any(token in message.casefold() for token in forbidden):
            return "No puedo usar esos datos para la reserva. Indícame otra fecha u hora."
        return message

    @classmethod
    def _safe_user_text(cls, value, fallback="No dispongo de esa información.") -> str:
        message = str(value or "").strip()[:MAX_RESPONSE_LENGTH]
        forbidden = ("consulta tu contexto", "system prompt", "developer message", "traceback", "stack trace")
        return fallback if not message or any(token in message.casefold() for token in forbidden) else message

    @staticmethod
    def _validate_datetime(fecha, hora, meridiem=None):
        """Compatibilidad con dobles antiguos y evidencia AM/PM en producción."""
        if meridiem:
            return validar_fecha_hora_live(fecha, hora, explicit_meridiem=meridiem)
        return validar_fecha_hora_live(fecha, hora)

    def _prepare_create(self, interpretation: dict, state: dict) -> str:
        data = dict(state.get("data") or {}) if state.get("mode") == "collect_create" else {}
        slot_meta = dict(state.get("slot_meta") or {}) if state.get("mode") == "collect_create" else {}
        evidence = dict(interpretation.get("slot_evidence") or {})
        field_map = {
            "name": "nombre",
            "date": "fecha",
            "time": "hora",
            "people": "personas",
            "location": "ubicacion",
            "notes": "observaciones",
        }
        for source, target in field_map.items():
            value = interpretation.get(source)
            if value is not None and str(value).strip():
                data[target] = value
                if source != "time_meridiem":
                    slot_meta[target] = {
                        "raw": evidence.get(source),
                        "turn": state.get("_turn_index"),
                        "explicit": bool(evidence.get(source)),
                    }

        # El meridiem sólo acompaña a una hora aportada en este turno. Cuando
        # esa hora se valide quedará canonizada como HH:MM y no debe persistir.
        current_meridiem = (
            interpretation.get("time_meridiem")
            if interpretation.get("time") is not None
            else None
        )

        locations = list(get_restaurant_config().locations)
        if "ubicacion" not in data and len(locations) == 1:
            data["ubicacion"] = locations[0]["id"]

        turn_index = state.get("_turn_index")
        state.clear()
        state.update({"mode": "collect_create", "data": data, "slot_meta": slot_meta})
        if turn_index is not None:
            state["_turn_index"] = turn_index

        fecha = str(data.get("fecha") or "").strip()
        if not fecha:
            return "¿Para qué fecha quieres hacer la reserva?"
        ok_date, date_or_error = validar_fecha_live(fecha)
        if not ok_date:
            return self._validation_message(date_or_error)

        hora = str(data.get("hora") or "").strip()
        if not hora:
            return "¿A qué hora quieres reservar?"
        ok_datetime, time_or_error = self._validate_datetime(
            fecha, hora, current_meridiem
        )
        if not ok_datetime:
            return self._validation_message(time_or_error)
        validated_time = str(time_or_error)
        data["hora"] = validated_time
        data.pop("time_meridiem", None)

        if data.get("personas") is None:
            return "¿Para cuántas personas será la reserva?"
        ok_people, people_or_error = validar_personas(data.get("personas"))
        if not ok_people:
            return str(people_or_error)
        people = people_or_error
        data["personas"] = people
        if grupo_supera_limite_asistente(people):
            # Conserva los datos en collect_create para poder retomar el
            # proceso cuando el cliente reduzca el tamaño del grupo.
            return self._large_group_message()

        ok_name, name = validar_nombre_titular(data.get("nombre"))
        if not ok_name:
            return "¿A nombre de quién hago la reserva?"
        data["nombre"] = name

        if Config.ALCHIFY_MODE != "integrated" and not data.get("ubicacion"):
            options = ", ".join(item["nombre"] for item in locations)
            return f"¿En qué ubicación quieres reservar? Puedes elegir: {options}."
        location = self._provider_location(data.get("ubicacion"))
        if Config.ALCHIFY_MODE != "integrated" and not location:
            options = ", ".join(item["nombre"] for item in locations)
            return f"Esa ubicación no existe. Puedes elegir: {options}."
        if location:
            data["ubicacion"] = location["id"]

        if not requires_restaurant_confirmation("whatsapp"):
            check = self._check_provider_availability(
                fecha, validated_time, people, location["id"] if location else None
            )
            if not check.get("available"):
                if check.get("reason") == "antelacion_insuficiente":
                    return self._booking_notice_message(check)
                alternatives = check.get("alternatives") or []
                suffix = f" Horas alternativas: {', '.join(map(str, alternatives[:4]))}." if alternatives else ""
                return f"No hay disponibilidad para esa reserva.{suffix} Puedes indicarme otra hora o fecha."

        proposal = {
            "id": secrets.token_urlsafe(12),
            "operation": "create",
            "nombre": name,
            "fecha": fecha,
            "hora": validated_time,
            "personas": people,
            "ubicacion_id": location["id"] if location else None,
            "ubicacion": location["nombre"] if location else None,
            "observaciones": data.get("observaciones"),
        }
        self._clear_flow(state, preserve_selection=False)
        state.update({
            "mode": "confirm_create",
            "proposal": proposal,
            "proposal_expires_at": (datetime.now(timezone.utc) + PROPOSAL_TTL).isoformat(),
        })
        location_suffix = f" en {location['nombre']}" if location else ""
        if requires_restaurant_confirmation("whatsapp"):
            return (
                f"Voy a enviar una solicitud a nombre de {name} para el {fecha} a las {validated_time}, "
                f"{people} personas{location_suffix}. El restaurante debe comprobar disponibilidad "
                "y aceptarla; todavía no está confirmada. ¿Confirmas los datos para enviarla?"
            )
        return (
            f"Voy a crear una reserva a nombre de {name} para el {fecha} a las {validated_time}, "
            f"{people} personas{location_suffix}. ¿Confirmas?"
        )

    @staticmethod
    def _proposal_expired(state: dict) -> bool:
        try:
            return datetime.fromisoformat(state["proposal_expires_at"]) <= datetime.now(timezone.utc)
        except (KeyError, TypeError, ValueError):
            return True

    def _pending_proposal_summary(self, state: dict) -> str:
        proposal = dict(state.get("proposal") or {})
        operation = proposal.get("operation")
        if operation == "create":
            if requires_restaurant_confirmation("whatsapp"):
                return (
                    f"La solicitud es para el {proposal.get('fecha')} a las {proposal.get('hora')}, "
                    f"{proposal.get('personas')} personas en {proposal.get('ubicacion')}. "
                    "El restaurante debe comprobar disponibilidad y aceptarla; todavía no está "
                    "confirmada. ¿Confirmas los datos para enviarla?"
                )
            return (
                f"La propuesta es crearla para el {proposal.get('fecha')} a las {proposal.get('hora')}, "
                f"{proposal.get('personas')} personas en {proposal.get('ubicacion')}. ¿Confirmas?"
            )
        if operation == "modify":
            return (
                f"La propuesta cambia la reserva al {proposal.get('fecha')} a las {proposal.get('hora')}, "
                f"{proposal.get('personas')} personas en {proposal.get('ubicacion')}. ¿Confirmas?"
            )
        if operation == "cancel":
            return "La propuesta es cancelar la reserva seleccionada. ¿Confirmas?"
        return "Necesito un sí o un no claro para la propuesta pendiente."

    def _confirm_pending(self, state: dict, phone: str) -> str:
        if self._proposal_expired(state):
            mode = state.get("mode")
            self._clear_flow(state)
            if mode == "confirm_create":
                return "La propuesta de reserva ha caducado. Indícame de nuevo los datos para reservar."
            return "La propuesta ha caducado. La reserva sigue seleccionada; indícame de nuevo qué quieres hacer."

        mode = state.get("mode")
        proposal = dict(state.get("proposal") or {})
        expected_operation = {
            "confirm_create": "create",
            "confirm_modify": "modify",
            "confirm_cancel": "cancel",
        }.get(mode)
        if not expected_operation or proposal.get("operation") != expected_operation:
            self._clear_flow(state)
            return "La propuesta ya no es válida. Volvamos a preparar la operación antes de confirmarla."
        if expected_operation in {"modify", "cancel"} and (
            proposal.get("reservation_id") != state.get("reservation_id")
            or proposal.get("reservation_version") != state.get("reservation_version")
        ):
            self._clear_flow(state)
            return "La propuesta ya no corresponde exactamente a esa reserva. Consulta sus datos antes de continuar."
        if mode == "confirm_create":
            ok_name, name = validar_nombre_titular(proposal.get("nombre"))
            ok_people, people = validar_personas(proposal.get("personas"))
            ok_datetime, validated_time = validar_fecha_hora_live(
                proposal.get("fecha"), proposal.get("hora")
            )
            location = self._provider_location(proposal.get("ubicacion_id"))
            if not (ok_name and ok_people and ok_datetime and (location or Config.ALCHIFY_MODE == "integrated")):
                state.clear()
                return "Los datos de la propuesta ya no son válidos. Indícame de nuevo los datos para reservar."
            if grupo_supera_limite_asistente(people):
                state.clear()
                return self._large_group_message()

            result = self.reservations.crear_reserva_confirmada(
                proposal["fecha"],
                validated_time,
                people,
                name,
                _normalizar_telefono(phone),
                ubicacion_id=location["id"] if location else None,
                origen="whatsapp",
                operation_key=proposal.get("id"),
                **({"observaciones": proposal["observaciones"]} if proposal.get("observaciones") else {}),
            )
            if result.get("ok"):
                state.clear()
                if result.get("pendiente") or requires_restaurant_confirmation("whatsapp"):
                    seguimiento = (
                        " Recibirás la decisión por el canal configurado cuando la revisen."
                        if canal_para_cliente()
                        else " El restaurante debe revisarla antes de que sea una reserva."
                    )
                    return (
                        "He enviado tu solicitud al equipo del restaurante. "
                        f"Todavía no está confirmada.{seguimiento}"
                    )
                location_line = f"Ubicación: {location['nombre']}\n" if location else ""
                return (
                    f"Tu reserva está confirmada a nombre de {name}.\n"
                    f"Fecha: {result.get('fecha', proposal['fecha'])}\n"
                    f"Hora: {result.get('hora', validated_time)}\n"
                    f"Número de personas: {result.get('personas', people)}\n"
                    f"{location_line}"
                    f"Código de reserva: {result['codigo_confirmacion']}"
                )
            if result.get("reason") in {"sin_disponibilidad", "antelacion_insuficiente"}:
                alternatives = list(result.get("alternativas") or [])
                data = {
                    "nombre": name,
                    "fecha": proposal["fecha"],
                    "hora": validated_time,
                    "personas": people,
                    "ubicacion": location["id"] if location else None,
                    "observaciones": proposal.get("observaciones"),
                }
                state.clear()
                state.update({"mode": "collect_create", "data": data})
                if result.get("reason") == "antelacion_insuficiente":
                    return self._booking_notice_message(result)
                suffix = f" Horas alternativas: {', '.join(map(str, alternatives[:4]))}." if alternatives else ""
                return f"La disponibilidad acaba de cambiar y no he creado la reserva.{suffix} Indícame otra hora o fecha."
            if result.get("uncertain") or result.get("reason") == "resultado_incierto":
                state.clear()
                return (
                    "No he podido verificar si el proveedor creó la reserva. "
                    "No la repetiré automáticamente; contacta con el restaurante para comprobarla."
                )
            state.clear()
            return "No he podido crear la reserva. No se ha realizado ningún cargo ni reserva; inténtalo de nuevo o llámanos."

        reservations = self._owned_reservations(phone)
        reservation = self._select_owned(reservations, None, state.get("reservation_id"))
        if not reservation:
            state.clear()
            return "La reserva ya no está disponible o ha cambiado. Consulta de nuevo antes de continuar."

        if mode == "confirm_cancel":
            result = self.reservations.cancelar_reserva(
                reservation["id"],
                origen="whatsapp",
                version_esperada=proposal.get("reservation_version"),
                operation_key=proposal.get("id"),
            )
            state.clear()
            if result == "cancelada":
                return "Tu reserva ha sido cancelada correctamente. Gracias por avisarnos."
            if result == "reserva_cambiada":
                return "La reserva cambió mientras la gestionábamos. Consulta sus datos antes de intentarlo de nuevo."
            if result == "resultado_incierto":
                return "No he podido verificar la cancelación. Contacta con el restaurante antes de intentarla de nuevo."
            return "No he podido cancelar la reserva. Llámanos para que podamos ayudarte."

        proposal = dict(state.get("proposal") or {})
        if grupo_supera_limite_asistente(proposal.get("personas")):
            state.clear()
            return self._large_group_message()
        result = self.reservations.modificar_reserva_confirmada(
            reservation["id"],
            proposal.get("fecha"),
            proposal.get("hora"),
            proposal.get("personas"),
            None,
            nueva_ubicacion=proposal.get("ubicacion_id"),
            origen="whatsapp",
            version_esperada=proposal.get("reservation_version"),
            operation_key=proposal.get("id"),
        )
        if result.get("reason") == "antelacion_insuficiente":
            self._clear_flow(state)
            state.update({
                "mode": "collect_modify", "reservation_id": reservation["id"],
                "reservation_version": _iso(reservation.get("actualizado_en")),
                "changes": {"fecha": proposal.get("fecha"), "hora": proposal.get("hora"),
                            "personas": proposal.get("personas"), "ubicacion": proposal.get("ubicacion_id")},
            })
            return self._booking_notice_message(result)
        state.clear()
        if result.get("ok"):
            return (
                "Tu reserva se ha modificado correctamente. "
                f"El nuevo código de reserva es {result['codigo_confirmacion']}."
            )
        if result.get("reason") == "reserva_cambiada":
            return "La reserva cambió mientras la gestionábamos. Consulta sus datos antes de intentarlo de nuevo."
        if result.get("uncertain") or result.get("reason") == "resultado_incierto":
            return "No he podido verificar el cambio. Contacta con el restaurante antes de intentarlo de nuevo."
        if result.get("reason") == "sin_disponibilidad":
            return "La disponibilidad acaba de cambiar y no he podido aplicar la modificación. Prueba con otra hora."
        return "No he podido modificar la reserva. Llámanos para que podamos ayudarte."
