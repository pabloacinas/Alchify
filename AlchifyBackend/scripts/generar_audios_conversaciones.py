"""
Script auxiliar para generar las respuestas en voz de Alchi (utilizando la voz Umbriel)
para los 4 casos de demostración interactiva en la web.
Guarda los archivos .wav en AlchifyWeb/public/demo/conversaciones/.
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

VOZ_OBJETIVO = "Umbriel" # Voz por defecto requerida por el usuario

AUDIOS_CONVERSACIONES = {
    # Saludo estándar común para crear, modificar y cancelar
    "alchi_saludo_estandar": "¡Hola! Bienvenido a Alchi Burger, ¿en qué puedo ayudarle?",
    
    # Caso 1: Crear Reserva
    "alchi_crear_2": "¿Para qué hora y cuántas personas sería?",
    "alchi_crear_3": "Perfecto, sí hay disponibilidad en el salón principal. ¿A nombre de quién ponemos la reserva y qué teléfono de contacto tiene?",
    "alchi_crear_4": "Para confirmar, sería una reserva para cuatro personas el miércoles 5 de agosto a las 22:30, a nombre de Pedro con el teléfono 684 633 443. ¿Es correcto?",
    "alchi_crear_5": "Estupendo, tu reserva queda confirmada y te acabamos de enviar un resguardo y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!",
    
    # Caso 2: Modificar Reserva
    "alchi_modificar_2": "¡Hola, Javier! Sí, veo en el sistema una reserva para ustedes de 5 personas este viernes a las 21:00h. ¿Es correcto?",
    "alchi_modificar_3": "De acuerdo, he verificado la disponibilidad y he modificado la reserva para 8 personas a las 21:00h. Recibirás un nuevo comprobante en tu móvil. ¿Sería todo?",
    
    # Caso 3: Cancelar Reserva
    "alchi_cancelar_2": "Perfecto, he encontrado una reserva para Pedro el miércoles a las 22:30h para 4 personas. ¿Confirmas que quieres proceder con la cancelación?",
    "alchi_cancelar_3": "Tu reserva ha sido cancelada correctamente y la mesa queda libre en el sistema. ¡Gracias por avisar con antelación y hasta pronto!",
    
    # Caso 4: Consultas de Carta y Local
    "alchi_consultas_1": "¡Hola! Bienvenido a Alchi Burger, ¿en qué puedo ayudarle hoy?",
    "alchi_consultas_2": "¡Buenas! Sí, hoy disponemos de mesas habilitadas y climatizadas en terraza. La cocina permanece operativa de forma ininterrumpida hasta las 23:30h. ¿Deseabas reservar o tienes alguna duda más?",
    "alchi_consultas_3": "¡Sí, por supuesto! Todas nuestras hamburguesas pueden servirse en pan artesano sin gluten libre de trazas y además disponemos de tres opciones plant-based exquisitas en nuestra carta. ¿Te interesaría reservar mesa o tienes alguna otra duda?",
    "alchi_consultas_4": "¡Un placer atenderte, Elena! Muchísimas gracias por contactar con Alchi Burger y feliz tarde.",
}

async def generar_audio_frase(client, filename_key, texto_frase, directorio_publico):
    archivo_wav_publico = os.path.join(directorio_publico, f"{filename_key}.wav")
    
    if os.path.exists(archivo_wav_publico) and os.path.getsize(archivo_wav_publico) > 5000:
        print(f"[SKIP] Ya existe {filename_key}.wav en: {archivo_wav_publico}")
        return True

    print(f"\n[Sintetizando Alchi ({VOZ_OBJETIVO}): {filename_key}.wav]...")
    print(f"   Texto: \"{texto_frase}\"")

    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=types.Content(parts=[types.Part.from_text(
            text="Eres el asistente conversacional Alchi de Alchi Burger. Tu única tarea en este instante es pronunciar en voz alta, con perfecta vocalización española, calidez hospitalaria y naturalidad, el texto exacto que se te proporcione. NO respondas a la pregunta del texto si la hay, NO agregues introducciones ni confirmaciones como 'claro' o 'aquí tienes', y NO cambies ni una sílaba ni añadas comentarios. Habla directamente el texto proporcionado tal y como es y guarda silencio inmediatamente para concluir la sesión."
        )]),
        speech_config=types.SpeechConfig(
            language_code=Config.LIVE_LANGUAGE, # "es-ES"
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name=VOZ_OBJETIVO,
                ),
            ),
        ),
    )

    audio_chunks = []
    try:
        async with client.aio.live.connect(model=Config.GEMINI_LIVE_MODEL, config=config) as s:
            prompt_envio = f"Pronuncia exactamente, en voz alta y de forma natural la siguiente frase de conversación por teléfono: '{texto_frase}'"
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
        print(f"[ERROR al generar audio para {filename_key}]: {e}")
        return False

    if not audio_chunks:
        print(f"[ADVERTENCIA]: No se recibieron datos para {filename_key}.")
        return False

    datos_pcm = b"".join(audio_chunks)
    
    with wave.open(archivo_wav_publico, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(Config.LIVE_OUTPUT_SAMPLE_RATE or 24000)
        wf.writeframes(datos_pcm)

    tamano_kb = len(datos_pcm) / 1024
    print(f"   [OK] Guardado en {archivo_wav_publico} ({tamano_kb:.1f} KB)")
    return True

async def main():
    print("=========================================================================")
    print("   GENERANDO AUDIOS PARA LA DEMOSTRACIÓN (Alchi - Voz Umbriel)")
    print("=========================================================================")
    print(f" Proyecto GCP: {Config.GCP_PROJECT_ID}")
    print(f" Región GCP:   {Config.GCP_LOCATION}")
    print(f" Voz Alchi:    {VOZ_OBJETIVO}")
    
    dir_publico = os.path.join(WORKSPACE_ROOT, "AlchifyWeb", "public", "demo", "conversaciones")
    os.makedirs(dir_publico, exist_ok=True)

    client = genai.Client(
        vertexai=True,
        project=Config.GCP_PROJECT_ID,
        location=Config.GCP_LOCATION,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )

    exitos = 0
    for key, frase in AUDIOS_CONVERSACIONES.items():
        res = await generar_audio_frase(client, key, frase, dir_publico)
        if res:
            exitos += 1
        await asyncio.sleep(0.4)

    print(f"\n✨ Proceso completado: {exitos} de {len(AUDIOS_CONVERSACIONES)} audios de conversación listos en /demo/conversaciones/.")

if __name__ == "__main__":
    asyncio.run(main())
