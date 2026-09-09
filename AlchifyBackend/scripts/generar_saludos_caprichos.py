"""Genera los saludos horarios de Caprichos con todas las voces de Gemini Live.

Cada voz se guarda en las carpetas ``audio/buenos_dias``,
``audio/buenas_tardes`` y ``audio/buenas_noches``. El backend escoge una de
ellas según la hora local real del restaurante.
"""

from __future__ import annotations

import argparse
import asyncio
import wave
from pathlib import Path

from google import genai
from google.genai import types


GREETING_PREFIXES = {
    "buenos_dias": "¡Buenos días!",
    "buenas_tardes": "¡Buenas tardes!",
    "buenas_noches": "¡Buenas noches!",
}


def greeting_for(restaurant_name: str, period: str) -> str:
    return (
        f"{GREETING_PREFIXES[period]} Gracias por llamar a {restaurant_name}. "
        "Soy el asistente virtual. ¿En qué puedo ayudarte?"
    )

VOICES = (
    "Umbriel", "Charon", "Puck", "Fenrir", "Achird", "Algenib", "Algieba",
    "Alnilam", "Orus", "Rasalgethi", "Sadachbia", "Sadaltager", "Schedar",
    "Zubenelgenubi", "Achernar", "Aoede", "Callirrhoe", "Despina", "Erinome",
    "Gacrux", "Kore", "Laomedeia", "Leda", "Pulcherrima", "Sulafat",
    "Vindemiatrix", "Zephyr",
)

CASTILIAN_SPEECH_INSTRUCTION = (
    "Lee únicamente el texto proporcionado con voz cálida y natural. Habla en "
    "español peninsular de España, con acento castellano neutro y sin rasgos de "
    "español latinoamericano. Pronuncia la z y la c ante e o i con el sonido "
    "interdental /θ/, distinto de /s/, como en «gracias». Usa una entonación "
    "propia de España, sin exagerarla. Vocaliza con claridad, no añadas ni "
    "cambies ninguna palabra y guarda silencio al terminar."
)

async def generate_voice(
    client: genai.Client,
    voice: str,
    output: Path,
    model: str,
    greeting: str,
    speech_instruction: str,
) -> None:
    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=types.Content(
            parts=[types.Part.from_text(text=speech_instruction)]
        ),
        speech_config=types.SpeechConfig(
            language_code="es-ES",
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice),
            ),
        ),
    )
    chunks: list[bytes] = []
    async with client.aio.live.connect(model=model, config=config) as session:
        await session.send_client_content(
            turns=types.Content(
                role="user",
                parts=[types.Part.from_text(
                    text=f"Pronuncia exactamente este saludo: '{greeting}'"
                )],
            ),
            turn_complete=True,
        )
        async for message in session.receive():
            content = message.server_content
            if content and content.model_turn:
                for part in content.model_turn.parts or ():
                    if part.inline_data and part.inline_data.data:
                        chunks.append(part.inline_data.data)
            if content and content.turn_complete:
                break
    if not chunks:
        raise RuntimeError(f"Gemini no devolvió audio para {voice}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24_000)
        wav.writeframes(b"".join(chunks))


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="alchify")
    parser.add_argument("--location", default="europe-southwest1")
    parser.add_argument("--model", default="gemini-live-2.5-flash-native-audio")
    parser.add_argument(
        "--restaurant",
        action="append",
        nargs=2,
        metavar=("NAME", "ASSETS_DIR"),
        help="Restaurante y directorio de assets. Se puede indicar varias veces.",
    )
    parser.add_argument(
        "--test-output",
        type=Path,
        help="Genera un único saludo de prueba sin publicar greeting.wav.",
    )
    parser.add_argument("--test-restaurant", default="Caprichos Oviedo")
    parser.add_argument("--test-voice", choices=VOICES, default="Umbriel")
    parser.add_argument("--test-period", choices=GREETING_PREFIXES, default="buenos_dias")
    args = parser.parse_args()

    if not args.test_output and not args.restaurant:
        parser.error("--restaurant NAME ASSETS_DIR es obligatorio salvo al usar --test-output")

    client = genai.Client(
        vertexai=True,
        project=args.project,
        location=args.location,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )
    if args.test_output:
        print(f"Generando prueba {args.test_period}: {args.test_restaurant} / {args.test_voice}...")
        await generate_voice(
            client,
            args.test_voice,
            args.test_output,
            args.model,
            greeting_for(args.test_restaurant, args.test_period),
            CASTILIAN_SPEECH_INSTRUCTION,
        )
        print(f"Saludo de prueba generado en {args.test_output}")
        return

    for restaurant_name, root_value in args.restaurant:
        root = Path(root_value)
        for period in GREETING_PREFIXES:
            greeting = greeting_for(restaurant_name, period)
            for voice in VOICES:
                output = root / "audio" / period / f"greeting_{voice.lower()}.wav"
                print(f"Generando {restaurant_name} / {period} / {voice}...")
                await generate_voice(client, voice, output, args.model, greeting, CASTILIAN_SPEECH_INSTRUCTION)

    print(f"Generadas {len(VOICES) * len(GREETING_PREFIXES)} voces horarias para cada restaurante.")


if __name__ == "__main__":
    asyncio.run(main())
