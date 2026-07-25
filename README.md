# Asistente Conversacional IA (Alchi)

Este repositorio contiene el sistema "Alchi", un asistente conversacional avanzado diseñado para un restaurante (Alchi Burger). El sistema está impulsado por Inteligencia Artificial y permite a los usuarios consultar información del restaurante (como la carta y el horario) de manera fluida y realizar reservas de forma automatizada mediante lenguaje natural.

El proyecto cuenta con capacidades multicanal, pudiendo ser utilizado tanto a través de una interfaz de texto o voz en local, como a través de una llamada telefónica real procesada en tiempo real.

## Arquitectura y Componentes Principales

El sistema se divide en varios módulos clave, destacando el **Núcleo (NucleoAlchi)** y el **Servidor de Telefonía**.

### 1. NucleoAlchi (El Cerebro del Sistema)

Es el componente central responsable de procesar la entrada del usuario y generar la respuesta adecuada. 

- **Flujo de Conversación con el LLM (`llm_chat.py`, `llm_provider.py`)**: 
  - Utiliza el modelo de Gemini (configurado a través de `config.py`) para mantener una conversación natural.
  - Se le inyecta un *System Prompt* detallado que incluye contexto RAG (Generación Aumentada por Recuperación) con la carta del restaurante y el horario (extraídos de PDFs a formato Markdown).
  - El LLM responde preguntas generales, pero tiene prohibido iniciar flujos de reserva por sí mismo. Si detecta intención de reserva, delega la tarea al sistema de reservas.

- **Flujo de Reservas (`reservas.py` - `GestorReservas`)**:
  - Es el módulo más crítico e implementa una máquina de estados para gestionar el proceso de reserva de principio a fin (estados como `INACTIVO`, `PIDIENDO_FECHA`, `ESPERANDO_CODIGO`, etc.).
  - **Extracción de Entidades (Híbrida)**: Emplea expresiones regulares (Regex) para una extracción rápida y determinista. Si la entrada es compleja, se apoya en un LLM como extractor secundario (que devuelve un JSON estructurado con la fecha, hora, personas, etc.).
  - **Interrupciones**: Si el usuario interrumpe el flujo de reserva con una pregunta (ej. "¿tenéis hamburguesa vegana?"), el sistema deriva temporalmente la pregunta al LLM principal y luego retoma la conversación recordando el dato que faltaba de la reserva.
  - **Confirmación Multicanal**: Tras encontrar disponibilidad en la base de datos (SQLite), el sistema genera un código de confirmación. Puede confirmar la reserva vía SMS (el usuario dicta el código por voz) o vía WhatsApp (el usuario responde "CONFIRMAR" al mensaje).

### 2. Servidor de Telefonía (`ServidorTelefonia/telefonia_server.py`)

Este módulo permite exponer el asistente a llamadas telefónicas reales usando **Twilio Voice** y WebSockets (`Media Streams`).

- **Funcionamiento (Modo Exclusivo Gemini Live)**: 
  - Cuando un usuario llama al número de Twilio, el servidor responde un TwiML con un stream al endpoint `/media`.
  - Se abre una conexión WebSocket bidireccional (`/media`) gestionada en tiempo real por `gestionar_media_live`. El audio mu-law (8kHz) de Twilio se convierte al vuelo y se conecta con una sesión de **Gemini Live Native Audio** sin intermediarios ni latencias innecesarias.
  - Todo el razonamiento y control de herramientas (como la consulta de mesas disponibles y creación de reservas) es gestionado directamente de manera asíncrona por Gemini Live, permitiendo interrupciones inmediatas y una voz fluida e hiper-realista.
- **WhatsApp Webhook**: Este servidor también gestiona las respuestas de los usuarios a través de WhatsApp (`/whatsapp/reply`), procesando comandos como "CONFIRMAR" o "CANCELAR" para reservas pendientes.

---

## Guía de Uso y Arranque

Para ejecutar el sistema, es necesario tener configurado el entorno de Python y todas las variables de entorno privadas.

### Requisitos Previos: Claves y Secretos (`private_secrets.py`)

**IMPORTANTE:** El sistema depende de servicios externos (Google Cloud y Twilio) y necesita un archivo con las claves privadas. Este archivo NO se sube al repositorio por seguridad.

Debes crear un archivo llamado `private_secrets.py` en la raíz del proyecto (junto a `requirements.txt`) con la siguiente estructura:

```python
"""Credenciales privadas locales (NO versionar)."""

# Google Cloud
GCP_PROJECT_ID = "tu-proyecto-gcp"
GCP_LOCATION = "us-central1"

# Twilio
TWILIO_ACCOUNT_SID = "tu-account-sid"
TWILIO_AUTH_TOKEN = "tu-auth-token"
TWILIO_SMS_FROM_NUMBER = "+1234567890"
TWILIO_WHATSAPP_FROM_NUMBER = "+0987654321"
```

### Modos de Ejecución

El proyecto ofrece diferentes modos de arranque según lo que desees probar, descritos originalmente en `Recursos/guia_arranque.md`:

#### 1. Modo Terminal (Local)
Ideal para pruebas rápidas directamente en la consola.

- **Modo texto (Chat escrito):**
  ```bash
  python NucleoAlchi/main.py
  ```
- **Modo voz en tiempo real con Gemini Live (Hablarle al ordenador):**
  ```bash
  python NucleoAlchi/main.py --voz
  ```

  Alchi usa exclusivamente **Gemini Live Native Audio** para todas las interacciones de voz en tiempo real. Esto ofrece una conversación bidireccional natural, con baja latencia e interrupción fluida sin depender de pipelines STT/TTS intermedios.

  Gemini Live requiere credenciales ADC de Google Cloud, el modelo
  `gemini-live-2.5-flash-native-audio` disponible en la región configurada y
  `google-genai>=1.72`. El backend Live local envía PCM16 a 16 kHz y reproduce
  PCM16 a 24 kHz. Las herramientas conversacionales de Alchi (reservas, SQLite y mensajería) se integran de forma nativa en la sesión Live mediante tool calling.

  Variables opcionales:

  ```powershell
  $env:GEMINI_TEXT_MODEL = "gemini-2.5-flash"
  $env:GEMINI_LIVE_MODEL = "gemini-live-2.5-flash-native-audio"
  $env:GEMINI_LIVE_LANGUAGE = "es-ES"
  $env:GEMINI_LIVE_VOICE = "Orus"
  $env:AUDIO_OUTPUT_DEVICE = "4"
  ```

  `AUDIO_OUTPUT_DEVICE` acepta el índice o nombre reconocido por `sounddevice`.
  Si se omite se usa la salida predeterminada del sistema. Para listar salidas:

  ```powershell
  python -c "import sounddevice as sd; print(sd.query_devices())"
  ```

#### 2. Modo Servidor Centralita
Levanta una interfaz web (panel) para interactuar o monitorizar.

- **Modo texto:**
  ```bash
  python NucleoAlchi/main.py --server
  ```
- **Modo voz (con interfaz web):**
  ```bash
  python NucleoAlchi/main.py --server --voz
  ```

#### 3. Modo Telefonía (Llamadas Reales con Twilio y Gemini Live)
Permite recibir llamadas telefónicas reales a través del número configurado en Twilio.

La telefonía funciona de forma nativa sobre **Gemini Live**: cuando entra una llamada, el endpoint `/media` crea una sesión Live dedicada, convierte audio mu-law 8 kHz de Twilio a PCM16 16 kHz para Gemini y transforma las respuestas PCM16 24 kHz de nuevo en frames mu-law hacia el usuario. Si el usuario interrumpe al asistente hablando, se envía el evento `clear` a Twilio descartando el audio en cola.

El saludo inicial es pronunciado directamente por la voz nativa del LLM al abrirse la sesión WebSocket. Cada llamada genera un registro completo y detallado con trazas, herramientas ejecutadas y eventos de cierre dentro del directorio `Logs/`.
Tras finalizar una acción decisiva como confirmar o cancelar una reserva, el servidor gestiona el final del flujo de audio y finaliza limpiamente el WebSocket con Twilio.

1. **Levantar servidor de telefonía (FastAPI):**
   ```bash
   uvicorn ServidorTelefonia.telefonia_server:app --port 5050
   ```
2. **Exponer el puerto al exterior con Ngrok (en otra terminal):**
   ```bash
   ngrok http 5050
   ```
3. **Configuración en Twilio:**
   Copia la URL segura (HTTPS) que te proporciona Ngrok y configúrala en la consola de Twilio para tu número:
   - Webhook de Voice: `https://<tu-url-ngrok>/voice`
   - Webhook de WhatsApp: `https://<tu-url-ngrok>/whatsapp/reply`
