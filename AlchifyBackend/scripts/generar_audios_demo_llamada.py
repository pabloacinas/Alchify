"""Genera el audio de la demo de llamadas de Alchi Burger.

La demo web sirve los WAV desde ``AlchifyWeb/public/demo``. Las respuestas
de Alchi se generan para las 27 voces seleccionables; las intervenciones del
cliente usan una voz fija por interlocutor para que la conversación suene
natural y el selector siga afectando solo a Alchi.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import wave
from pathlib import Path

from google import genai
from google.genai import types


VOICES = (
    "Umbriel", "Charon", "Puck", "Fenrir", "Achird", "Algenib", "Algieba",
    "Alnilam", "Orus", "Rasalgethi", "Sadachbia", "Sadaltager", "Schedar",
    "Zubenelgenubi", "Achernar", "Aoede", "Callirrhoe", "Despina", "Erinome",
    "Gacrux", "Kore", "Laomedeia", "Leda", "Pulcherrima", "Sulafat",
    "Vindemiatrix", "Zephyr",
)

GREETING = "¡Hola! Gracias por llamar a Alchi Burger. ¿En qué puedo ayudarte?"

ALCHI_LINES = {
    "crear-reserva": {
        1: GREETING,
        2: "Claro. ¿Para cuántas personas?",
        3: "¿A qué hora os gustaría venir?",
        4: "Perfecto. ¿Preferís comedor o terraza?",
        5: "Sí, tengo disponibilidad en terraza a las diez y media. ¿A nombre de quién hago la reserva?",
        6: "¿Me indicas un teléfono de contacto?",
        7: "Perfecto. Serían cuatro personas este viernes a las diez y media de la noche, en terraza, a nombre de Pedro. ¿Lo confirmo?",
        8: "Listo, la reserva está confirmada. Te hemos enviado un comprobante por whatsapp. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!",
    },
    "modificar-reserva": {
        1: GREETING,
        2: "He encontrado una reserva para cinco personas a las nueve de la noche. ¿Qué quieres modificar?",
        3: "Déjame comprobar... Hay disponibilidad para ocho personas a las nueve. ¿Quieres que cambie la reserva de cinco a ocho personas?",
        4: "Hecho. La reserva queda modificada para ocho personas a las nueve de la noche.",
        5: "A ti. ¡Hasta el viernes!",
    },
    "cancelar-reserva": {
        1: GREETING,
        2: "He encontrado una reserva para cuatro personas a las diez y media de la noche, en terraza. ¿Es esa?",
        3: "¿Confirmas que quieres cancelarla?",
        4: "Listo, la reserva ha quedado cancelada.",
        5: "Gracias a ti por avisarnos. ¡Hasta otra!",
    },
    "consultas-carta": {
        1: GREETING,
        2: "Sí. Tenemos una terraza con barra propia y columpios para que jueguen los niños.",
        3: "Sí, el comedor interior dispone de aire acondicionado.",
        4: "La cocina está abierta hasta las 3 y media de la tarde.",
        5: "Sí, tenemos aparcamento privado exclusivo para clientes.",
        6: "A ti. ¡Hasta pronto!",
    },
}

CLIENT_LINES = {
    "crear-reserva": (
        "Orus",
        (
            "Hola, buenas. Quería reservar para cenar este viernes.",
            "Para cuatro.",
            "Sobre las diez y media de la noche.",
            "Terraza, si puede ser.",
            "A nombre de Pedro.",
            "Usa este mismo.",
            "Sí, perfecto.",
        ),
    ),
    "modificar-reserva": (
        "Charon",
        (
            "Hola. Tengo una reserva para este viernes a nombre de Javier y quería cambiarla.",
            "Al final vamos a ser ocho.",
            "Sí, por favor.",
            "Perfecto, muchas gracias.",
        ),
    ),
    "cancelar-reserva": (
        "Orus",
        (
            "Hola, quería cancelar una reserva que tengo para este viernes a nombre de Pedro.",
            "Sí, esa misma.",
            "Sí.",
            "Perfecto, gracias.",
        ),
    ),
    "consultas-carta": (
        "Aoede",
        (
            "Hola. Una pregunta, ¿tenéis terraza?",
            "Vale. ¿Y el comedor tiene aire acondicionado?",
            "Perfecto. Y otra cosa, ¿hasta qué hora abre la cocina?",
            "Vale, gracias. ¿Y se puede aparcar por allí?",
            "Perfecto, era eso. Muchas gracias.",
        ),
    ),
}

ALCHI_INSTRUCTION = (
    "Pronuncia únicamente el texto proporcionado como Alchi, el asistente telefónico de "
    "Alchi Burger. Habla en español peninsular de España con dicción muy clara, tono "
    "cálido, profesional y cercano. Debe sonar como una conversación telefónica real: "
    "ritmo natural, pausas breves y entonación humana, sin teatralidad. No añadas, "
    "elimines ni cambies ninguna palabra. Guarda silencio al terminar."
)

CLIENT_INSTRUCTION = (
    "Pronuncia únicamente el texto proporcionado como un cliente que llama a un "
    "restaurante desde su móvil. Habla en español peninsular de España con tono "
    "cotidiano, espontáneo y natural, algo menos formal que el asistente, manteniendo "
    "una dicción clara. No añadas, elimines ni cambies ninguna palabra. Guarda silencio "
    "al terminar."
)


async def synthesize(
    client: genai.Client,
    *,
    voice: str,
    text: str,
    output: Path,
    instruction: str,
    model: str,
    overwrite: bool,
) -> None:
    if output.exists() and not overwrite:
        return
    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=types.Content(parts=[types.Part.from_text(text=instruction)]),
        speech_config=types.SpeechConfig(
            language_code="es-ES",
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice),
            ),
        ),
    )
    chunks: list[bytes] = []
    last_error: Exception | None = None
    for attempt in range(1, 4):
        chunks = []
        try:
            async with client.aio.live.connect(model=model, config=config) as session:
                await session.send_client_content(
                    turns=types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=f"Pronuncia exactamente: '{text}'")],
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
            if chunks:
                break
            last_error = RuntimeError("Gemini no devolvió audio")
        except Exception as error:
            last_error = error
        if attempt < 3:
            await asyncio.sleep(attempt)
    if not chunks:
        raise RuntimeError(f"No se pudo generar {output}") from last_error

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp.wav")
    with wave.open(str(temporary), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24_000)
        wav.writeframes(b"".join(chunks))
    os.replace(temporary, output)


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="alchify")
    parser.add_argument("--location", default="europe-southwest1")
    parser.add_argument("--model", default="gemini-live-2.5-flash-native-audio")
    parser.add_argument(
        "--demo-dir",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "AlchifyWeb" / "public" / "demo",
    )
    parser.add_argument("--voices", nargs="+", choices=VOICES)
    parser.add_argument("--skip-clients", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    selected_voices = tuple(args.voices) if args.voices else VOICES

    client = genai.Client(
        vertexai=True,
        project=args.project,
        location=args.location,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )
    client_total = 0 if args.skip_clients else sum(len(lines) for _, lines in CLIENT_LINES.values())
    assistant_total = sum(len(lines) for lines in ALCHI_LINES.values())
    total = len(selected_voices) * assistant_total + client_total
    completed = 0

    for voice in selected_voices:
        voice_id = voice.lower()
        print(f"Generando voz de Alchi: {voice}...")
        for scenario, lines in ALCHI_LINES.items():
            for number, text in lines.items():
                output = args.demo_dir / scenario / f"{voice_id}_{number}.wav"
                await synthesize(
                    client, voice=voice, text=text, output=output,
                    instruction=ALCHI_INSTRUCTION, model=args.model, overwrite=args.overwrite,
                )
                completed += 1

    if not args.skip_clients:
        for scenario, (voice, lines) in CLIENT_LINES.items():
            print(f"Generando cliente de {scenario}: {voice}...")
            for number, text in enumerate(lines, start=1):
                output = args.demo_dir / scenario / f"cliente_{number}.wav"
                await synthesize(
                    client, voice=voice, text=text, output=output,
                    instruction=CLIENT_INSTRUCTION, model=args.model, overwrite=args.overwrite,
                )
                completed += 1

    print(f"Audios de demo preparados: {completed}/{total}.")


if __name__ == "__main__":
    asyncio.run(main())
