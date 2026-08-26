"""Genera el saludo de Caprichos con todas las voces de Gemini Live.

Los audios de cada voz se guardan en ``audio/voices`` de las dos sedes. La voz
Kore se publica además como ``audio/greeting.wav``, que es el objeto cargado por
el backend durante el arranque.
"""

from __future__ import annotations

import argparse
import asyncio
import wave
from pathlib import Path

from google import genai
from google.genai import types


GREETINGS = {
    "oviedo": "Hola, gracias por llamar a Caprichos Oviedo. Soy su asistente virtual. ¿En qué puedo ayudarle?",
    "salinas": "Hola, gracias por llamar a Caprichos Salinas. Soy su asistente virtual. ¿En qué puedo ayudarle?",
}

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
    client: genai.Client, voice: str, output: Path, model: str, greeting: str
) -> None:
    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=types.Content(
            parts=[types.Part.from_text(text=CASTILIAN_SPEECH_INSTRUCTION)]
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
    parser.add_argument("--oviedo", type=Path)
    parser.add_argument("--salinas", type=Path)
    parser.add_argument(
        "--test-output",
        type=Path,
        help="Genera un único saludo de prueba sin publicar greeting.wav.",
    )
    parser.add_argument("--test-sede", choices=GREETINGS, default="oviedo")
    parser.add_argument("--test-voice", choices=VOICES, default="Kore")
    args = parser.parse_args()

    if not args.test_output and (args.oviedo is None or args.salinas is None):
        parser.error("--oviedo y --salinas son obligatorios salvo al usar --test-output")

    client = genai.Client(
        vertexai=True,
        project=args.project,
        location=args.location,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )
    if args.test_output:
        print(f"Generando prueba {args.test_sede} / {args.test_voice}...")
        await generate_voice(
            client,
            args.test_voice,
            args.test_output,
            args.model,
            GREETINGS[args.test_sede],
        )
        print(f"Saludo de prueba generado en {args.test_output}")
        return

    for sede, root in (("oviedo", args.oviedo), ("salinas", args.salinas)):
        greeting = GREETINGS[sede]
        for voice in VOICES:
            filename = f"greeting_{voice.lower()}.wav"
            output = root / "audio" / "voices" / filename
            print(f"Generando {sede} / {voice}...")
            await generate_voice(client, voice, output, args.model, greeting)
        greeting_file = root / "audio" / "greeting.wav"
        greeting_file.write_bytes((root / "audio" / "voices" / "greeting_kore.wav").read_bytes())

    print(f"Generadas {len(VOICES)} voces para cada sede; greeting.wav usa Kore.")


if __name__ == "__main__":
    asyncio.run(main())
