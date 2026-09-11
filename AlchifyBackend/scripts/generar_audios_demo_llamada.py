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

GREETING = "¡Hola! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?"

ALCHI_LINES = {
    "crear-reserva": {
        1: GREETING,
        2: "¿Para qué hora y cuántas personas sería?",
        3: "Perfecto, sí hay disponibilidad en el salón principal. ¿A nombre de quién ponemos la reserva y qué teléfono de contacto tiene?",
        4: "Para confirmar, sería una reserva para cuatro personas el miércoles 5 de agosto a las 22:30, a nombre de Pedro con el teléfono 684 633 443. ¿Es correcto?",
        5: "Estupendo, tu reserva queda confirmada y te acabamos de enviar un resguardo y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!",
    },
    "modificar-reserva": {
        2: "¡Hola, Javier! Sí, veo en el sistema una reserva para ustedes de 5 personas este viernes a las 21:00h. ¿Es correcto?",
        3: "De acuerdo, he verificado la disponibilidad y he modificado la reserva para 8 personas a las 21:00h. Recibirás un nuevo comprobante en tu móvil. ¿Sería todo?",
    },
    "cancelar-reserva": {
        2: "Perfecto, he encontrado una reserva para Pedro el miércoles a las 22:30h para 4 personas. ¿Confirmas que quieres proceder con la cancelación?",
        3: "Tu reserva ha sido cancelada correctamente y la mesa queda libre en el sistema. ¡Gracias por avisar con antelación y hasta pronto!",
    },
    "consultas-carta": {
        2: "¡Buenas! Sí, hoy disponemos de mesas habilitadas y climatizadas en terraza. La cocina permanece operativa de forma ininterrumpida hasta las 23:30h. ¿Deseabas reservar o tienes alguna duda más?",
        3: "¡Sí, por supuesto! Todas nuestras hamburguesas pueden servirse en pan artesano sin gluten libre de trazas y además disponemos de tres opciones plant-based exquisitas en nuestra carta. ¿Te interesaría reservar mesa o tienes alguna otra duda?",
        4: "¡Un placer atenderte, Elena! Muchísimas gracias por contactar con Alchi Burger y feliz tarde.",
    },
}

CLIENT_LINES = {
    "crear-reserva": (
        "Orus",
        (
            "Hola, buenas. Mira quería reservar para cenar el miércoles.",
            "¿Podría ser para las 10:30 de la noche para cuatro personas?",
            "A nombre de Pedro y el teléfono es el 684 633 443.",
            "Sí, es correcto.",
        ),
    ),
    "modificar-reserva": (
        "Charon",
        (
            "Hola, buenas. Tenía una reserva a nombre de Javier este viernes.",
            "Sí, es correcto. Mira, te dije que íbamos cinco, pero al final vamos a ir ocho. ¿Podría ser?",
            "Sí, eso es todo. ¡Muchísimas gracias!",
        ),
    ),
    "cancelar-reserva": (
        "Orus",
        (
            "Hola, buenas tardes, mira, tenía una reserva para el miércoles a nombre de Pedro. Era porque la quería cancelar.",
            "Sí, es esa, cancelada.",
        ),
    ),
    "consultas-carta": (
        "Aoede",
        (
            "Hola, buenas. Quería saber si hoy tenéis abierta la terraza y hasta qué hora tenéis operativa la cocina por la noche.",
            "¡Qué bien! Y una duda rápida sobre la carta: ¿disponéis de pan sin gluten para las hamburguesas y alguna opción vegetariana?",
            "¡Ay, qué maravilla! Con eso es suficiente, era para organizarnos. Muchísimas gracias por todo, nos vemos esta noche.",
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
    total = len(selected_voices) * 15 + client_total
    completed = 0

    for voice in selected_voices:
        voice_id = voice.lower()
        greeting = args.demo_dir / "crear-reserva" / f"{voice_id}_1.wav"
        print(f"Generando voz de Alchi: {voice}...")
        await synthesize(
            client, voice=voice, text=GREETING, output=greeting,
            instruction=ALCHI_INSTRUCTION, model=args.model, overwrite=args.overwrite,
        )
        completed += 1
        for scenario in ("modificar-reserva", "cancelar-reserva", "consultas-carta"):
            destination = args.demo_dir / scenario / f"{voice_id}_1.wav"
            destination.parent.mkdir(parents=True, exist_ok=True)
            if args.overwrite or not destination.exists():
                destination.write_bytes(greeting.read_bytes())
            completed += 1
        for scenario, lines in ALCHI_LINES.items():
            for number, text in lines.items():
                if scenario == "crear-reserva" and number == 1:
                    continue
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
