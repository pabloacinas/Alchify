"""Shared appointment tools; proposals are bound to phone and a later user turn."""
import asyncio, secrets, time
from datetime import datetime, timezone
from google.genai import types
from alchify_clinics.appointments.service import ServicioCitasReal, phone
from alchify_clinics.appointments.domain import AppointmentDomainError
from alchify_clinics.config import Config


class LiveTurnOrchestrator:
    def __init__(self, gestor=None, telefono_llamante=None, state=None, **kwargs):
        self.service = getattr(gestor, "servicio", None) or ServicioCitasReal()
        self.state = state if state is not None else {}
        self.phone = None
        self.actualizar_telefono_llamante(telefono_llamante)
        self.cache = {}
        self.lock = asyncio.Lock()

    def actualizar_telefono_llamante(self, value):
        try:
            self.phone = phone(value)
        except AppointmentDomainError:
            pass

    @property
    def cita_activa(self):
        return bool(self.state.get("proposal"))

    flujo_cita_activo = cita_activa

    def debe_retener_audio_proximo_turno(self):
        return self.cita_activa

    def registrar_turno_cliente(self, text):
        self.state["turn"] = self.state.get("turn", 0) + 1
        self.state["last_user_text"] = text

    def registrar_turno_asistente(self, text):
        if self.state.get("proposal") and text.strip():
            self.state["proposal"]["presented"] = True

    def run(self, name, args):
        if not isinstance(args, dict):
            return {"error": "argumentos_invalidos", "exito": False}
        required = {
            "comprobar_disponibilidad": ("fecha",),
            "preparar_cita": ("fecha", "hora", "nombre"),
            "preparar_modificacion": ("id", "fecha", "hora"),
            "preparar_cancelacion": ("id",),
            "confirmar_cita": ("propuesta_id",),
            "confirmar_modificacion": ("propuesta_id",),
            "confirmar_cancelacion": ("propuesta_id",),
        }
        missing = [
            k
            for k in required.get(name, ())
            if k not in args or args[k] is None or args[k] == ""
        ]
        if missing:
            return {
                "estado": "datos_incompletos",
                "exito": False,
                "datos_faltantes": missing,
            }
        for key in ("fecha", "hora", "nombre", "propuesta_id", "codigo"):
            if key in args and (not isinstance(args[key], str) or len(args[key]) > 160):
                return {"error": "argumentos_invalidos", "exito": False}
        if "id" in args and (
            not isinstance(args["id"], int)
            or isinstance(args["id"], bool)
            or args["id"] <= 0
        ):
            return {"error": "argumentos_invalidos", "exito": False}
        if name == "consultar_hora_actual":
            return {"ahora": datetime.now(timezone.utc).isoformat()}
        if name == "comprobar_disponibilidad":
            return self.service.availability(args["fecha"])
        if name == "abandonar_gestion_cita":
            self.state.pop("proposal", None)
            return {"estado": "abandonada"}
        if name == "solicitar_confirmacion_transferencia":
            if not Config.TRANSFER_ENABLED:
                return {"error": "transferencia_no_disponible"}
            self.state["transfer_turn"] = self.state.get("turn", 0)
            return {"estado": "pedir_confirmacion_transferencia"}
        if name == "transferir_a_recepcion":
            if args.get("confirmacion") != "si":
                return {"error": "confirmacion_requerida", "exito": False}
            if not Config.TRANSFER_ENABLED or self.state.get(
                "transfer_turn", self.state.get("turn", 0)
            ) >= self.state.get("turn", 0):
                return {"error": "confirmacion_requerida"}
            self.state.pop("transfer_turn", None)
            return {"exito": True, "accion": "transferir", "estado": "transferir"}
        if not self.phone:
            return {
                "error": "telefono_no_identificado",
                "instruccion": "Ofrece contacto con recepción.",
            }
        if name == "consultar_cita":
            return {
                "citas": [
                    r
                    for r in self.service.list(self.phone)
                    if r["estado"] in ("confirmada", "pendiente")
                ]
            }
        preparing = {
            "preparar_cita": "crear",
            "preparar_modificacion": "modificar",
            "preparar_cancelacion": "cancelar",
        }
        confirming = {
            "confirmar_cita": "crear",
            "confirmar_modificacion": "modificar",
            "confirmar_cancelacion": "cancelar",
        }
        if name in preparing:
            operation = preparing[name]
            if operation != "crear":
                active = [
                    r
                    for r in self.service.list(self.phone)
                    if r["estado"] in ("confirmada", "pendiente")
                ]
                if len(active) > 1:
                    code = str(args.get("codigo", "")).upper()
                    if (
                        not code
                        or code not in self.state.get("last_user_text", "").upper()
                        or not any(
                            r["id"] == args.get("id")
                            and r["codigo_confirmacion"] == code
                            for r in active
                        )
                    ):
                        return {
                            "error": "seleccion_ambigua",
                            "instruccion": "Pide al paciente el código de la cita que desea gestionar.",
                        }
            data = dict(args)
            if operation != "crear":
                found = [
                    r
                    for r in self.service.list(self.phone)
                    if r["id"] == args.get("id")
                    and r["estado"] in ("confirmada", "pendiente")
                ]
                if not found:
                    return {"error": "cita_no_encontrada"}
                data["version"] = found[0]["version"]
            self.state["proposal"] = {
                "id": secrets.token_hex(16),
                "operation": operation,
                "data": data,
                "turn": self.state.get("turn", 0),
                "expires": time.time() + 300,
            }
            return {
                "estado": "propuesta_preparada",
                "propuesta_id": self.state["proposal"]["id"],
                "datos": data,
                "instruccion": "Resume los datos y pide confirmación. No ejecutes hasta el siguiente turno.",
            }
        if name in confirming:
            proposal = self.state.get("proposal")
            if args.get("confirmacion") != "si":
                return {
                    "estado": "confirmacion_rechazada"
                    if args.get("confirmacion") == "no"
                    else "confirmacion_ambigua"
                }
            if proposal and not proposal.get("presented"):
                return {"estado": "propuesta_no_presentada"}
            if (
                not proposal
                or proposal["id"] != args.get("propuesta_id")
                or proposal["operation"] != confirming[name]
            ):
                return {"error": "propuesta_invalida"}
            if (
                proposal["expires"] < time.time()
                or self.state.get("turn", 0) <= proposal["turn"]
            ):
                return {"error": "confirmacion_posterior_requerida"}
            result = self.service.mutate(
                proposal["operation"],
                proposal["data"],
                operation_key=proposal["id"],
                telephone=self.phone,
                origin=self.state.get("origin", "voz"),
            )
            self.state.pop("proposal", None)
            return result
        return {"error": "herramienta_desconocida"}

    async def procesar(self, tool_call_id, nombre, argumentos):
        async with self.lock:
            if tool_call_id and tool_call_id in self.cache:
                return self.cache[tool_call_id]
            try:
                result = await asyncio.to_thread(self.run, nombre, argumentos)
            except AppointmentDomainError as error:
                result = {"exito": False, "error": error.code, "message": error.message}
            if tool_call_id:
                self.cache[tool_call_id] = result
                if len(self.cache) > 256:
                    self.cache.pop(next(iter(self.cache)))
            return result

    async def procesar_function_call(self, call):
        result = await self.procesar(call.id, call.name, dict(call.args or {}))
        return types.FunctionResponse(id=call.id, name=call.name, response=result)
