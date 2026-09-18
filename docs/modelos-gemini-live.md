# Modelos Gemini para el asistente de llamadas

Referencia operativa para elegir `GEMINI_LIVE_PROVIDER` y
`GEMINI_LIVE_MODEL`. La disponibilidad de modelos cambia con frecuencia: antes
de promover un modelo a producción, confirmar su acceso y cuota en el proyecto
o cuenta que vaya a ejecutar las llamadas.

## Elección rápida

| Objetivo | Proveedor | Modelo | Estado en Alchify |
| --- | --- | --- | --- |
| Operación estable con Vertex AI | `vertex` | `gemini-live-2.5-flash-native-audio` | Sustituto directo y recomendado |
| Probar el agente Live más reciente con API key | `gemini_api` | `gemini-3.8-live` | Requiere adaptar la reanudación de sesión de Gemini API |
| Casos complejos con razonamiento y varias tools | `gemini_api` | `gemini-3.8-live-extended-thinking` | Requiere adaptar tools asíncronas e `interaction_status` |

No se debe combinar un modelo de Gemini Developer API con `vertex`, ni un
modelo específico de Vertex con `gemini_api` sin comprobar antes que el
catálogo del proveedor lo admite.

## Vertex AI

Configuración actual recomendada para los servicios de telefonía:

```env
GEMINI_LIVE_PROVIDER=vertex
GEMINI_LIVE_MODEL=gemini-live-2.5-flash-native-audio
```

| Modelo | Modalidad | Uso recomendado | Disponibilidad relevante |
| --- | --- | --- | --- |
| `gemini-live-2.5-flash-native-audio` | Audio a audio, texto, imagen y vídeo | Asistente de reservas, tools, transcripciones, cambio de idioma y voz nativa de baja latencia | Disponible en `europe-southwest1`; GA |
| `gemini-3.5-transcribe-live-preview` | Audio a texto | Transcripción o subtitulado en tiempo real como componente auxiliar | No sustituye a un agente de voz: no genera respuesta de audio |

`gemini-3.8-live` no está disponible como modelo de Vertex AI en la región
actual de este proyecto. Si se usa con `GEMINI_LIVE_PROVIDER=vertex`, Vertex
responde con un error de modelo no encontrado y la llamada no puede abrir la
sesión Live.

Fuentes: [Gemini 2.5 Flash Live para Vertex AI](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/2-5-flash-live-api)
y [modelos Live de Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api).

## Gemini Developer API con API key

Configuración base para pruebas:

```env
GEMINI_LIVE_PROVIDER=gemini_api
GEMINI_LIVE_MODEL=gemini-3.8-live
GEMINI_API_KEY=CONFIGURADA_FUERA_DEL_REPO
```

| Modelo | Modalidad | Uso recomendado | Compatibilidad con el flujo actual |
| --- | --- | --- | --- |
| `gemini-3.8-live` | Audio a audio, texto, imagen y vídeo | Primera prueba recomendada: conversación de reservas con baja latencia y function calling | Cercano al flujo actual; revisar la reanudación de sesión de Gemini API |
| `gemini-3.8-live-extended-thinking` | Audio a audio, texto, imagen y vídeo | Solicitudes ambiguas, razonamiento de varios pasos y herramientas lentas | No es sustitución directa: exige tools `NON_BLOCKING` e interpretar `interaction_status` |
| `gemini-3.1-flash-live-preview` | Audio a audio | Comparativas con la generación Live anterior | Modelo legado; no recomendado para nuevas pruebas salvo benchmark |
| `gemini-3.5-live-translate-preview` | Audio a audio traducido y transcripción | Interpretación simultánea multilingüe | No sirve para reservas: no admite function calling |
| `gemini-3.5-transcribe-live` | Audio a texto | Transcripción en streaming, analítica o monitorización de llamadas | Complemento, no sustituto de la voz del agente |
| `gemini-3.1-flash-tts-preview` | Texto a audio | Generar locuciones o saludos pregrabados | No es una sesión Live bidireccional |

Fuentes: [catálogo de Gemini API](https://ai.google.dev/gemini-api/docs/models),
[Gemini 3.8 Live](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-live),
[Live Extended Thinking](https://ai.google.dev/gemini-api/docs/live-api/thinking)
y [Live Translate](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-live-translate-preview).

## Reglas de cambio de proveedor

1. Para volver a Vertex, cambiar conjuntamente el proveedor y el modelo:

   ```env
   GEMINI_LIVE_PROVIDER=vertex
   GEMINI_LIVE_MODEL=gemini-live-2.5-flash-native-audio
   ```

2. Para probar Gemini Developer API, cambiar ambos valores al mismo tiempo y
   configurar `GEMINI_API_KEY` como variable de entorno del servicio.

3. Nunca cambiar sólo `GEMINI_LIVE_PROVIDER`: un modelo válido para un
   proveedor puede no existir en el otro.

4. Tras cada cambio, desplegar una nueva revisión y verificar `/health/ready`
   antes de realizar una llamada real.
