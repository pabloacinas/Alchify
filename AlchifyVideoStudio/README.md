# AlchifyVideoStudio

Pipeline por planos para anuncios verticales. El modo `fixture` es el predeterminado de pruebas y no usa red. `STUDIO_ALLOW_PAID=0` bloquea la creación de proveedores Vertex aunque haya credenciales.

## Clip simple

La sección **Clip simple** genera una única toma sin crear campaña, guion, voz, storyboard ni montaje. Permite elegir un modelo habilitado en el registry, prompt, instrucciones de realización, duración, resolución, formato y, cuando el contrato del modelo lo permita, primer y último fotograma.

Los clips tienen historial y estado propios en `studio_simple_clips`. Una generación Vertex exige `STUDIO_ALLOW_PAID=1`, bucket configurado y un `max_microusd` explícito que cubra la estimación. El modo fixture comprueba todo el flujo sin red ni coste.

## Voz Vertex

La voz por defecto es `gemini-3.1-flash-tts-preview` en Vertex AI. Cada campaña incluye `brief.voice` con `base_voice`, instrucciones de estilo, tono/emoción, ritmo, `locale`/acento y `audio_tags`; `scene_voice_overrides` permite variarlos por bloque/escena. El registry decide proveedor y modelo; el pipeline no presupone Gemini para otros adaptadores TTS.

Gemini TTS usa `es-ES`, devuelve PCM 16-bit mono a 24 kHz y el adaptador lo encapsula en WAV antes del montaje. Las etiquetas de audio se añaden únicamente si el modelo declarado las soporta.

## Vídeo Vertex

El registry mantiene controles separados para `first_frame`, `last_frame`, imágenes de sujeto y referencias, además de resolución, duración y relación de aspecto. Los contract tests habilitan solamente first frame y first+last frame para Veo 3.1; referencias de sujeto y referencias generales permanecen en cero hasta contar con un contrato verificable.

`veo-3.1-fast-generate-001` se enruta para `draft`; `veo-3.1-generate-001` para `standard` y `final`. Ambos contratos incluyen 4/6/8 segundos, 9:16/16:9 y 720p/1080p. `live_verified` sigue en `false`: los tests validan el contrato local, no gastan ni afirman acceso/cuota del proyecto.

## Verificación sin gasto

```powershell
$env:STUDIO_TEST_DATABASE_URL='postgresql+psycopg://studio_test@127.0.0.1:55435/studio_test'
.venv\Scripts\python -m pytest -q
```

No cambies `STUDIO_ALLOW_PAID=0` para estas pruebas.
