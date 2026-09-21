"""Genera el audio de la demo de llamadas de Alchi Burger.

La demo web sirve los WAV desde ``AlchifyWeb/public/demo``. Tanto Alchi como
el cliente se sintetizan con Kore usando direcciones distintas para evitar el
antiguo lote de cientos de variantes por voz.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import wave
from pathlib import Path

from google import genai
from google.genai import types


VOICE = "Kore"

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
            "Hola, buenas. Quería reservar para cenar este viernes.",
            "Para cuatro.",
            "Sobre las diez y media de la noche.",
            "Terraza, si puede ser.",
            "A nombre de Pedro.",
            "Usa este mismo.",
            "Sí, perfecto.",
    ),
    "modificar-reserva": (
            "Hola. Tengo una reserva para este viernes a nombre de Javier y quería cambiarla.",
            "Al final vamos a ser ocho.",
            "Sí, por favor.",
            "Perfecto, muchas gracias.",
    ),
    "cancelar-reserva": (
            "Hola, quería cancelar una reserva que tengo para este viernes a nombre de Pedro.",
            "Sí, esa misma.",
            "Sí.",
            "Perfecto, gracias.",
    ),
    "consultas-carta": (
            "Hola. Una pregunta, ¿tenéis terraza?",
            "Vale. ¿Y el comedor tiene aire acondicionado?",
            "Perfecto. Y otra cosa, ¿hasta qué hora abre la cocina?",
            "Vale, gracias. ¿Y se puede aparcar por allí?",
            "Perfecto, era eso. Muchas gracias.",
    ),
}

ALCHI_INSTRUCTION = (
    "Habla en español peninsular de España, con acento castellano neutro y natural. "
    "Utiliza una voz cálida, profesional y cercana, como un asistente telefónico real de "
    "un restaurante. La dicción debe ser muy clara, pero sin sonar artificial, "
    "excesivamente formal ni como un locutor publicitario. Mantén un ritmo conversacional "
    "natural, con pausas breves y una entonación humana y espontánea. Evita la teatralidad, "
    "la exageración y la entonación plana. Pronuncia la z y la c ante e o i con el sonido "
    "interdental /θ/, propio del español de España, como en «gracias». Evita rasgos de "
    "pronunciación latinoamericana. Debe sonar como una conversación telefónica real: "
    "amable, resolutiva, relajada y profesional. Pronuncia únicamente el texto proporcionado, "
    "sin añadir, eliminar ni cambiar palabras. Guarda silencio al terminar."
)

CLIENT_INSTRUCTION = (
    "Habla como un cliente real llamando por teléfono a un restaurante desde su móvil. "
    "Usa español peninsular de España, con acento castellano neutro. El tono debe ser "
    "cotidiano, espontáneo, relajado y natural, algo menos formal que el asistente. Mantén "
    "una dicción clara, pero no excesivamente perfecta. Usa un ritmo conversacional normal, "
    "con pequeñas pausas naturales y una entonación humana. La frase debe sonar improvisada, "
    "no leída ni ensayada. No suenes como un locutor, un anuncio, un asistente virtual ni una "
    "lectura de texto. Evita una voz excesivamente energética o teatral. Pronuncia únicamente "
    "el texto proporcionado, sin añadir, eliminar ni cambiar palabras. Guarda silencio al terminar."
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
    config = types.GenerateContentConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=types.SpeechConfig(
            language_code="es-ES",
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice),
            ),
        ),
    )
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            response = await client.aio.models.generate_content(
                model=model,
                contents=f"{instruction}\n\nDi exactamente este texto en español de España:\n{text}",
                config=config,
            )
            parts = response.candidates[0].content.parts if response.candidates else ()
            chunks = [part.inline_data.data for part in parts or () if part.inline_data and part.inline_data.data]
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
    parser.add_argument("--location", default="global")
    parser.add_argument("--model", default="gemini-3.1-flash-tts-preview")
    parser.add_argument(
        "--demo-dir",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "AlchifyWeb" / "public" / "demo",
    )
    parser.add_argument("--skip-clients", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    client = genai.Client(
        vertexai=True,
        project=args.project,
        location=args.location,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )
    client_total = 0 if args.skip_clients else sum(len(lines) for lines in CLIENT_LINES.values())
    assistant_total = sum(len(lines) for lines in ALCHI_LINES.values())
    total = assistant_total + client_total
    completed = 0

    print(f"Generando voz de Alchi: {VOICE}...")
    for scenario, lines in ALCHI_LINES.items():
        for number, text in lines.items():
            output = args.demo_dir / scenario / f"{VOICE.lower()}_{number}.wav"
            await synthesize(
                client, voice=VOICE, text=text, output=output,
                instruction=ALCHI_INSTRUCTION, model=args.model, overwrite=args.overwrite,
            )
            completed += 1

    if not args.skip_clients:
        for scenario, lines in CLIENT_LINES.items():
            print(f"Generando cliente de {scenario}: {VOICE}...")
            for number, text in enumerate(lines, start=1):
                output = args.demo_dir / scenario / f"cliente_{number}.wav"
                await synthesize(
                    client, voice=VOICE, text=text, output=output,
                    instruction=CLIENT_INSTRUCTION, model=args.model, overwrite=args.overwrite,
                )
                completed += 1

    print(f"Audios de demo preparados: {completed}/{total}.")


if __name__ == "__main__":
    asyncio.run(main())
