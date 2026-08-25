"""Genera el saludo de Caprichos con todas las voces de Gemini Live.

Los audios de cada voz se guardan en ``audio/voices`` de las dos sedes. La voz
Kore se publica además como ``audio/greeting.wav``, que es el objeto cargado por
el backend durante el arranque.
"""

from __future__ import annotations

import argparse
import asyncio
import shutil
import wave
from pathlib import Path

from google import genai
from google.genai import types


GREETING = (
    "Hola, soy Alchi, el asistente virtual de la vinoteca y hamburguesería "
    "Caprichos. ¿En qué puedo ayudarle?"
)

VOICES = (
    "Umbriel", "Charon", "Puck", "Fenrir", "Achird", "Algenib", "Algieba",
    "Alnilam", "Orus", "Rasalgethi", "Sadachbia", "Sadaltager", "Schedar",
    "Zubenelgenubi", "Achernar", "Aoede", "Callirrhoe", "Despina", "Erinome",
    "Gacrux", "Kore", "Laomedeia", "Leda", "Pulcherrima", "Sulafat",
    "Vindemiatrix", "Zephyr",
)


async def generate_voice(client: genai.Client, voice: str, output: Path, model: str) -> None:
    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=types.Content(parts=[types.Part.from_text(text=(
            "Pronuncia únicamente el texto proporcionado, con perfecta vocalización "
            "española, calidez y naturalidad. No añadas ni cambies ninguna palabra y "
            "guarda silencio al terminar."
        ))]),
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
                    text=f"Pronuncia exactamente este saludo: '{GREETING}'"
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
    parser.add_argument("--oviedo", type=Path, required=True)
    parser.add_argument("--salinas", type=Path, required=True)
    args = parser.parse_args()

    client = genai.Client(
        vertexai=True,
        project=args.project,
        location=args.location,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )
    for voice in VOICES:
        filename = f"greeting_{voice.lower()}.wav"
        oviedo_file = args.oviedo / "audio" / "voices" / filename
        salinas_file = args.salinas / "audio" / "voices" / filename
        print(f"Generando {voice}...")
        await generate_voice(client, voice, oviedo_file, args.model)
        salinas_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(oviedo_file, salinas_file)

    for root in (args.oviedo, args.salinas):
        shutil.copyfile(root / "audio" / "voices" / "greeting_kore.wav", root / "audio" / "greeting.wav")
    print(f"Generadas {len(VOICES)} voces para Oviedo y Salinas; greeting.wav usa Kore.")


if __name__ == "__main__":
    asyncio.run(main())
