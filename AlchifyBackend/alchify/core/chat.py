"""Flujo de conversación de texto compartido por los puntos de entrada."""

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt
from alchify.llm.chat import generar_respuesta_stream
from alchify.reservations import GestorReservas
from alchify.restaurant.runtime import get_restaurant_config


def procesar_turno(msg, cliente, carta_md, markdown_horario, gestor, historial, logger=None):
    """Genera los chunks de respuesta y actualiza el historial al finalizar."""
    def log(mensaje):
        if logger:
            getattr(logger, "info", logger)(mensaje)
        else:
            print(mensaje)

    if gestor.hay_flujo_reserva_activo() or gestor.detectar_intencion(msg):
        import time

        inicio = time.perf_counter()
        respuesta = gestor.procesar_turno(msg)
        log(f"[LATENCIA] L2 (Lógica Backend): {time.perf_counter() - inicio:.2f}s")

        if isinstance(respuesta, dict) and respuesta.get("tipo") == "interrupcion":
            pregunta = respuesta["pregunta"]
            estado_pendiente = respuesta["estado_pendiente"]
            prompt = crear_system_prompt(carta_md, markdown_horario)
            prompt += (
                "\n\nIMPORTANTE: El usuario ha interrumpido el flujo de reserva para hacer "
                "una pregunta. Responde brevemente a su duda y TERMINA tu respuesta recordando "
                f"obligatoriamente la pregunta pendiente de la reserva: '{estado_pendiente}'."
            )
            mensajes = [{"role": "system", "content": prompt}, *historial, {"role": "user", "content": pregunta}]
            log("\n[DEBUG] Interrupción detectada. Derivando pregunta al LLM principal...")
            texto = ""
            for chunk in generar_respuesta_stream(cliente, mensajes, model=Config.GEMINI_MODEL, temperature=Config.TEMPERATURE, max_tokens=Config.MAX_TOKENS):
                texto += chunk
                yield chunk
            historial.extend(({"role": "user", "content": pregunta}, {"role": "assistant", "content": texto}))
            return

        mesas = gestor.datos.get("mesa_ids", [])
        if not mesas and gestor.ultima_accion == "RESERVA_CONFIRMADA":
            mesas = gestor.ultima_mesas_asignadas
        log(f"\n[DEBUG] Datos: {gestor.datos}")
        log(f"[DEBUG] Mesas asignadas: {mesas if mesas else 'ninguna'}")
        log(f"[DEBUG] Estado: {gestor.estado}")
        log(f"[DEBUG] Acción: {gestor.ultima_accion}")
        log(f"[DEBUG] Sistema: {respuesta}\n")
        yield respuesta
        return

    prompt = crear_system_prompt(carta_md, markdown_horario)
    mensajes = [{"role": "system", "content": prompt}, *historial, {"role": "user", "content": msg}]
    texto = ""
    for chunk in generar_respuesta_stream(cliente, mensajes, model=Config.GEMINI_MODEL, temperature=Config.TEMPERATURE, max_tokens=Config.MAX_TOKENS):
        texto += chunk
        yield chunk
    historial.extend(({"role": "user", "content": msg}, {"role": "assistant", "content": texto}))


def chatear(cliente, carta_md, markdown_horario):
    """Ejecuta el modo texto interactivo."""
    print("\n" + "=" * 60)
    assistant_name = get_restaurant_config().assistant_name
    print(f"  ASISTENTE {assistant_name.upper()}  ")
    print("=" * 60 + "\n")
    gestor = GestorReservas(llm_client=cliente)
    historial = []

    while True:
        try:
            mensaje = input("Tú: ").strip()
            if mensaje.lower() in ["salir", "exit", "quit"]:
                print("\nHasta pronto.\n")
                break
            if not mensaje:
                continue
            print(f"{assistant_name}: ", end="", flush=True)
            for chunk in procesar_turno(mensaje, cliente, carta_md, markdown_horario, gestor, historial):
                print(chunk, end="", flush=True)
            print("\n")
        except KeyboardInterrupt:
            print("\n\nAdiós.")
            break
        except Exception as error:
            print(f"\nError: {error}")
            break
