"""Punto de entrada del asistente Alchify."""

import argparse
import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["USE_TORCH"] = "True"

from alchify.core.chat import chatear, procesar_turno
from alchify.core.context import cargar_contexto_restaurante
from alchify.core.prompts import crear_system_prompt
from alchify.llm.client import obtener_cliente
from alchify.restaurant import initialize_restaurant_config


def main():
    parser = argparse.ArgumentParser(description="Asistente Alchify")
    parser.add_argument("--voz", action="store_true", help="Modo conversación en tiempo real por voz (Gemini Live para terminal)")
    parser.add_argument("--texto", action="store_true", help="Modo terminal por texto (por defecto)")
    args = parser.parse_args()

    initialize_restaurant_config()
    print("\nIniciando asistente...")
    carta_md, horario_md = cargar_contexto_restaurante()
    if not carta_md:
        print("Error cargando carta.")
        return

    cliente = obtener_cliente()
    if args.voz:
        from alchify.voice.live.local_loop import iniciar_bucle_voz_live

        iniciar_bucle_voz_live(
            cliente,
            carta_md,
            horario_md,
            procesar_turno,
            crear_system_prompt(carta_md, horario_md, modo_voz_live=True),
        )
    else:
        chatear(cliente, carta_md, horario_md)


if __name__ == "__main__":
    main()
