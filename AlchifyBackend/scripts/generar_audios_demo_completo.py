"""
Script completo para generar todas las frases de conversación de Alchi
en TODOS los escenarios de la demo, para TODAS las 27 voces disponibles en Gemini Live / Chirp 3 HD.

Estructura de carpetas generadas en AlchifyWeb/public/demo/:
  /crear-reserva/{voz_key}_1.wav hasta {voz_key}_5.wav
  /modificar-reserva/{voz_key}_1.wav hasta {voz_key}_3.wav
  /cancelar-reserva/{voz_key}_1.wav hasta {voz_key}_3.wav
  /consultas-carta/{voz_key}_1.wav hasta {voz_key}_4.wav
"""

import asyncio
import os
import sys
import wave
import shutil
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

VOCES_DISPONIBLES = {
    # Masculinas
    "umbriel": "Umbriel", "charon": "Charon", "puck": "Puck", "fenrir": "Fenrir",
    "achird": "Achird", "algenib": "Algenib", "algieba": "Algieba", "alnilam": "Alnilam",
    "orus": "Orus", "rasalgethi": "Rasalgethi", "sadachbia": "Sadachbia", "sadaltager": "Sadaltager",
    "schedar": "Schedar", "zubenelgenubi": "Zubenelgenubi",
    # Femeninas
    "achernar": "Achernar", "aoede": "Aoede", "callirrhoe": "Callirrhoe", "despina": "Despina",
    "erinome": "Erinome", "gacrux": "Gacrux", "kore": "Kore", "laomedeia": "Laomedeia",
    "leda": "Leda", "pulcherrima": "Pulcherrima", "sulafat": "Sulafat", "vindemiatrix": "Vindemiatrix",
    "zephyr": "Zephyr",
}

SALUDO_ESTANDAR = "¡Hola! Bienvenido a Alchi Burger, ¿en qué puedo ayudarle?"

ESCENARIOS_Y_FRASES = {
    "crear-reserva": [
        (1, SALUDO_ESTANDAR),
        (2, "¿Para qué hora y cuántas personas sería?"),
        (3, "Perfecto, sí hay disponibilidad en el salón principal. ¿A nombre de quién ponemos la reserva y qué teléfono de contacto tiene?"),
        (4, "Para confirmar, sería una reserva para cuatro personas el miércoles 5 de agosto a las 22:30, a nombre de Pedro con el teléfono 684 633 443. ¿Es correcto?"),
        (5, "Estupendo, tu reserva queda confirmada y te acabamos de enviar un resguardo y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!"),
    ],
    "modificar-reserva": [
        (1, SALUDO_ESTANDAR), # Se copiará de crear-reserva para ahorrar llamadas API
        (2, "¡Hola, Javier! Sí, veo en el sistema una reserva para ustedes de 5 personas este viernes a las 21:00h. ¿Es correcto?"),
        (3, "De acuerdo, he verificado la disponibilidad y he modificado la reserva para 8 personas a las 21:00h. Recibirás un nuevo comprobante en tu móvil. ¿Sería todo?"),
    ],
    "cancelar-reserva": [
        (1, SALUDO_ESTANDAR), # Se copiará de crear-reserva para ahorrar llamadas API
        (2, "Perfecto, he encontrado una reserva para Pedro el miércoles a las 22:30h para 4 personas. ¿Confirmas que quieres proceder con la cancelación?"),
        (3, "Tu reserva ha sido cancelada correctamente y la mesa queda libre en el sistema. ¡Gracias por avisar con antelación y hasta pronto!"),
    ],
    "consultas-carta": [
        (1, "¡Hola! Bienvenido a Alchi Burger, ¿en qué puedo ayudarle hoy?"),
        (2, "¡Buenas! Sí, hoy disponemos de mesas habilitadas y climatizadas en terraza. La cocina permanece operativa de forma ininterrumpida hasta las 23:30h. ¿Deseabas reservar o tienes alguna duda más?"),
        (3, "¡Sí, por supuesto! Todas nuestras hamburguesas pueden servirse en pan artesano sin gluten libre de trazas y además disponemos de tres opciones plant-based exquisitas en nuestra carta. ¿Te interesaría reservar mesa o tienes alguna otra duda?"),
        (4, "¡Un placer atenderte, Elena! Muchísimas gracias por contactar con Alchi Burger y feliz tarde."),
    ]
}

async def sintetizar_frase_voz(client, nombre_api, texto_frase, archivo_salida):
    if os.path.exists(archivo_salida) and os.path.getsize(archivo_salida) > 4000:
        return True

    for intento in range(3):
        config = types.LiveConnectConfig(
            response_modalities=[types.Modality.AUDIO],
            system_instruction=types.Content(parts=[types.Part.from_text(
                text="Eres el asistente conversacional Alchi de Alchi Burger. Tu única tarea en este instante es pronunciar en voz alta, con perfecta vocalización española (castellano de España es-ES), calidez hospitalaria y naturalidad, el texto exacto que se te proporcione. NO respondas a la pregunta del texto si la hay, NO agregues introducciones ni confirmaciones como 'claro' o 'aquí tienes', y NO cambies ni una sílaba ni añadas comentarios. Habla directamente el texto proporcionado tal y como es y guarda silencio inmediatamente para concluir la sesión."
            )]),
            speech_config=types.SpeechConfig(
                language_code="es-ES",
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
                prompt_envio = f"Pronuncia exactamente, en voz alta y de forma natural la siguiente frase de conversación por teléfono en castellano: '{texto_frase}'"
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
            
            if audio_chunks:
                datos_pcm = b"".join(audio_chunks)
                with wave.open(archivo_salida, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(Config.LIVE_OUTPUT_SAMPLE_RATE or 24000)
                    wf.writeframes(datos_pcm)
                return True
        except Exception as e:
            print(f"   [Intento {intento+1} fallido para {os.path.basename(archivo_salida)}]: {e}")
            await asyncio.sleep(1.5)
            
    return False

async def main():
    print("=========================================================================")
    print("   GENERANDO AUDIOS DE DEMOSTRACIÓN COMPLETA (4 ESCENARIOS x 27 VOCES)")
    print("=========================================================================")
    print(f" Proyecto GCP: {Config.GCP_PROJECT_ID}")
    print(f" Región GCP:   {Config.GCP_LOCATION}")

    base_demo_dir = os.path.join(WORKSPACE_ROOT, "AlchifyWeb", "public", "demo")
    for escenario in ESCENARIOS_Y_FRASES.keys():
        os.makedirs(os.path.join(base_demo_dir, escenario), exist_ok=True)

    client = genai.Client(
        vertexai=True,
        project=Config.GCP_PROJECT_ID,
        location=Config.GCP_LOCATION,
        http_options=types.HttpOptions(api_version="v1beta1"),
    )

    total_frases = len(VOCES_DISPONIBLES) * sum(len(f) for f in ESCENARIOS_Y_FRASES.values())
    procesados = 0
    generados = 0

    for voz_key, nombre_api in VOCES_DISPONIBLES.items():
        print(f"\n🎧 Procesando voz: {nombre_api} ({voz_key})...")
        
        # 1. Primero generamos crear-reserva (incluye el saludo estándar 1)
        dir_crear = os.path.join(base_demo_dir, "crear-reserva")
        saludo_1_path = os.path.join(dir_crear, f"{voz_key}_1.wav")
        
        for idx_frase, texto in ESCENARIOS_Y_FRASES["crear-reserva"]:
            path_salida = os.path.join(dir_crear, f"{voz_key}_{idx_frase}.wav")
            if not (os.path.exists(path_salida) and os.path.getsize(path_salida) > 4000):
                print(f"   Sintetizando crear-reserva/{voz_key}_{idx_frase}.wav...")
                exito = await sintetizar_frase_voz(client, nombre_api, texto, path_salida)
                if exito: generados += 1
                await asyncio.sleep(0.3)
            procesados += 1
        
        # 2. Modificar reserva (copiamos el saludo de crear-reserva si existe)
        dir_modificar = os.path.join(base_demo_dir, "modificar-reserva")
        for idx_frase, texto in ESCENARIOS_Y_FRASES["modificar-reserva"]:
            path_salida = os.path.join(dir_modificar, f"{voz_key}_{idx_frase}.wav")
            if idx_frase == 1:
                if os.path.exists(saludo_1_path) and (not os.path.exists(path_salida) or os.path.getsize(path_salida) < 4000):
                    shutil.copyfile(saludo_1_path, path_salida)
            else:
                if not (os.path.exists(path_salida) and os.path.getsize(path_salida) > 4000):
                    print(f"   Sintetizando modificar-reserva/{voz_key}_{idx_frase}.wav...")
                    exito = await sintetizar_frase_voz(client, nombre_api, texto, path_salida)
                    if exito: generados += 1
                    await asyncio.sleep(0.3)
            procesados += 1

        # 3. Cancelar reserva (copiamos el saludo de crear-reserva si existe)
        dir_cancelar = os.path.join(base_demo_dir, "cancelar-reserva")
        for idx_frase, texto in ESCENARIOS_Y_FRASES["cancelar-reserva"]:
            path_salida = os.path.join(dir_cancelar, f"{voz_key}_{idx_frase}.wav")
            if idx_frase == 1:
                if os.path.exists(saludo_1_path) and (not os.path.exists(path_salida) or os.path.getsize(path_salida) < 4000):
                    shutil.copyfile(saludo_1_path, path_salida)
            else:
                if not (os.path.exists(path_salida) and os.path.getsize(path_salida) > 4000):
                    print(f"   Sintetizando cancelar-reserva/{voz_key}_{idx_frase}.wav...")
                    exito = await sintetizar_frase_voz(client, nombre_api, texto, path_salida)
                    if exito: generados += 1
                    await asyncio.sleep(0.3)
            procesados += 1

        # 4. Consultas carta
        dir_consultas = os.path.join(base_demo_dir, "consultas-carta")
        for idx_frase, texto in ESCENARIOS_Y_FRASES["consultas-carta"]:
            path_salida = os.path.join(dir_consultas, f"{voz_key}_{idx_frase}.wav")
            if not (os.path.exists(path_salida) and os.path.getsize(path_salida) > 4000):
                print(f"   Sintetizando consultas-carta/{voz_key}_{idx_frase}.wav...")
                exito = await sintetizar_frase_voz(client, nombre_api, texto, path_salida)
                if exito: generados += 1
                await asyncio.sleep(0.3)
            procesados += 1

    print(f"\n✨ ¡Proceso completo! {procesados} archivos verificados/organizados en AlchifyWeb/public/demo/ ({generados} nuevos generados).")

if __name__ == "__main__":
    asyncio.run(main())
