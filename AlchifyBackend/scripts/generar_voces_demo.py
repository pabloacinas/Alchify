"""
Script auxiliar para generar los fragmentos de audio de demostración con todas las voces
Masculinas y Femeninas de Chirp 3 HD / Gemini Live y guardarlas en AlchifyWeb/public/demo.
"""

import asyncio
import os
import sys
import wave
from google import genai
from google.genai import types

if sys.platform.startswith('win'):
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'replace')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'replace')

BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_ROOT = os.path.dirname(BACKEND_ROOT)
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)

from alchify.config import Config

SALUDO_ALCHI = "¡Hola! Soy Alchi, el asistente virtual de Alchi Burger, ¿en qué puedo ayudarle?"

# Todas las voces masculinas y femeninas según la documentación oficial de Chirp 3 HD / Gemini
VOCES_DISPONIBLES = {
    # Hombres / Masculinas
    "umbriel": {"nombre_api": "Umbriel", "genero": "Masculina", "defecto": True},
    "charon": {"nombre_api": "Charon", "genero": "Masculina"},
    "puck": {"nombre_api": "Puck", "genero": "Masculina"},
    "fenrir": {"nombre_api": "Fenrir", "genero": "Masculina"},
    "achird": {"nombre_api": "Achird", "genero": "Masculina"},
    "algenib": {"nombre_api": "Algenib", "genero": "Masculina"},
    "algieba": {"nombre_api": "Algieba", "genero": "Masculina"},
    "alnilam": {"nombre_api": "Alnilam", "genero": "Masculina"},
    "orus": {"nombre_api": "Orus", "genero": "Masculina"},
    "rasalgethi": {"nombre_api": "Rasalgethi", "genero": "Masculina"},
    "sadachbia": {"nombre_api": "Sadachbia", "genero": "Masculina"},
    "sadaltager": {"nombre_api": "Sadaltager", "genero": "Masculina"},
    "schedar": {"nombre_api": "Schedar", "genero": "Masculina"},
    "zubenelgenubi": {"nombre_api": "Zubenelgenubi", "genero": "Masculina"},

    # Mujeres / Femeninas
    "achernar": {"nombre_api": "Achernar", "genero": "Femenina"},
    "aoede": {"nombre_api": "Aoede", "genero": "Femenina"},
    "callirrhoe": {"nombre_api": "Callirrhoe", "genero": "Femenina"},
    "despina": {"nombre_api": "Despina", "genero": "Femenina"},
    "erinome": {"nombre_api": "Erinome", "genero": "Femenina"},
    "gacrux": {"nombre_api": "Gacrux", "genero": "Femenina"},
    "kore": {"nombre_api": "Kore", "genero": "Femenina"},
    "laomedeia": {"nombre_api": "Laomedeia", "genero": "Femenina"},
    "leda": {"nombre_api": "Leda", "genero": "Femenina"},
    "pulcherrima": {"nombre_api": "Pulcherrima", "genero": "Femenina"},
    "sulafat": {"nombre_api": "Sulafat", "genero": "Femenina"},
    "vindemiatrix": {"nombre_api": "Vindemiatrix", "genero": "Femenina"},
    "zephyr": {"nombre_api": "Zephyr", "genero": "Femenina"},
}

async def generar_audio_voz(client, key_voz, info_voz, directorio_publico):
    nombre_api = info_voz["nombre_api"]
    genero = info_voz["genero"]
    archivo_wav_publico = os.path.join(directorio_publico, f"alchi_voz_{key_voz}.wav")
    
    if os.path.exists(archivo_wav_publico) and os.path.getsize(archivo_wav_publico) > 5000:
        print(f"[SKIP] Ya existe el audio web para {nombre_api} ({genero}): {archivo_wav_publico}")
        return True

    print(f"\n[Sintetizando voz {genero}: {nombre_api} ({key_voz})]...")

    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=types.Content(parts=[types.Part.from_text(
            text="Eres el asistente conversacional Alchi. Tu única tarea en este instante es pronunciar en voz alta, con perfecta vocalización española, calidez hospitalaria y naturalidad, el texto exacto que se te proporcione. NO respondas a la pregunta, NO agregues introducciones ni confirmaciones como 'claro' o 'aquí tienes', y NO cambies ni una sílaba. Habla directamente el texto proporcionado y guarda silencio inmediatamente para concluir la sesión."
        )]),
        speech_config=types.SpeechConfig(
            language_code=Config.LIVE_LANGUAGE,
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name=nombre_api,
                ),
            ),
        ),
    )

    audio_chunks = []
    try:
        async with client.aio.live.connect(model=Config.GEMINI_LIVE_MODEL, config=config) as s:
            prompt_envio = f"Pronuncia exactamente y de forma profesional el siguiente saludo: '{SALUDO_ALCHI}'"
            await s.send(input=prompt_envio, end_of_turn=True)

            async for msg in s.receive():
                sc = msg.server_content
                if sc:
                    if sc.model_turn:
                        for part in sc.model_turn.parts or []:
                            if part.inline_data and part.inline_data.data:
                                audio_chunks.append(part.inline_data.data)
                    if sc.turn_complete:
                        break
    except Exception as e:
        print(f"[ERROR al generar audio para {nombre_api}]: {e}")
        return False

    if not audio_chunks:
        print(f"[ADVERTENCIA]: No se recibieron datos de audio para la voz {nombre_api}.")
        return False

    datos_pcm = b"".join(audio_chunks)
    
    with wave.open(archivo_wav_publico, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(Config.LIVE_OUTPUT_SAMPLE_RATE or 24000)
        wf.writeframes(datos_pcm)

    tamano_kb = len(datos_pcm) / 1024
    print(f"   [OK] Audio guardado para reproductor web en: {archivo_wav_publico} ({tamano_kb:.1f} KB)")
    return True

async def main():
    print("=========================================================================")
    print("   GENERA VOCES (MASCULINAS Y FEMENINAS) DE ALCHIFY (Chirp 3 HD / Live)")
    print("=========================================================================")
    print(f" Proyecto GCP: {Config.GCP_PROJECT_ID}")
    print(f" Región GCP:   {Config.GCP_LOCATION}")
    print(f" Saludo:       \"{SALUDO_ALCHI}\"")

    # En Next.js todos los recursos estáticos del cliente deben ir en /public
    dir_publico = os.path.join(WORKSPACE_ROOT, "AlchifyWeb", "public", "demo")
    os.makedirs(dir_publico, exist_ok=True)

    client = genai.Client(
        vertexai=True,
        project=Config.GCP_PROJECT_ID,
        location=Config.GCP_LOCATION,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )

    exitos = 0
    for key_voz, info in VOCES_DISPONIBLES.items():
        res = await generar_audio_voz(client, key_voz, info, dir_publico)
        if res:
            exitos += 1
        await asyncio.sleep(0.3)

    print(f"\nProceso completado: {exitos} de {len(VOCES_DISPONIBLES)} voces verificadas en AlchifyWeb/public/demo.")

if __name__ == "__main__":
    asyncio.run(main())
