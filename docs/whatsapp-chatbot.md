# Chatbot de WhatsApp

## Ubicación del código

El subsistema conversacional está concentrado en `AlchifyBackend/alchify/whatsapp_chatbot/`:
la fachada del servicio, la interpretación Gemini, los flujos de reserva, la
selección, las sesiones PostgreSQL y el webhook de Twilio están separados por
responsabilidad. `alchify/messaging/whatsapp.py` queda reservado al transporte.

## Activación

El chatbot está desactivado por defecto. Cada servicio Cloud Run debe conservar
su propio sender de WhatsApp apuntando a su propio endpoint:

```text
https://<servicio-del-restaurante>/whatsapp/reply
```

Antes de activarlo:

1. Ejecutar el Job de migración con `alembic upgrade head`.
2. Opcionalmente, crear y aprobar en Twilio el template alternativo de utilidad descrito abajo.
3. Configurar estas variables en el servicio del restaurante:

```dotenv
WHATSAPP_ENABLED=true
WHATSAPP_CHATBOT_ENABLED=true
GEMINI_WHATSAPP_MODEL=gemini-2.5-flash-lite
GEMINI_WHATSAPP_LOCATION=europe-southwest1
# Opcional mientras se prepara el template alternativo:
TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT=HX...
```

Al arrancar en producción, el backend rechaza una configuración con el chatbot
activo si falta el sender o WhatsApp está deshabilitado. Si el SID alternativo
está vacío, se utiliza temporalmente el template normal. Para desactivarlo basta
con `WHATSAPP_CHATBOT_ENABLED=false`; el webhook original vuelve a usarse sin
otros cambios.

## Template alternativo

Debe registrarse como template de utilidad y mantener exactamente siete
variables:

```text
Hola {{1}}. Tu reserva en {{2}} está confirmada.

Fecha: {{3}}
Hora: {{4}}
Número de personas: {{5}}
Código de reserva: {{6}}
Ubicación: {{7}}

¿Necesitas ayuda? Responde a este mensaje para consultar información del local, modificar o cancelar tu reserva. Nuestro asistente de WhatsApp te guiará.

Gracias por tu reserva.
```

El backend selecciona el SID de forma automática:

- chatbot desactivado: `TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE`;
- chatbot activado con SID alternativo: `TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT`;
- chatbot activado sin SID alternativo: `TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE`.

## Alcance y seguridad

El número remitente es la identidad de la conversación. Solo se consultan
reservas activas del mismo restaurante y teléfono. Gemini interpreta intenciones
y responde preguntas con el contexto ya cargado del local, pero nunca escribe
en PostgreSQL. Las modificaciones y cancelaciones naturales requieren resumen y
una confirmación posterior; `CANCELAR <código>` conserva el atajo inmediato.

La conversación se conserva 24 horas y guarda como máximo ocho turnos. La
referencia de una reserva seleccionada puede reutilizarse hasta siete días, pero una propuesta que puede crear, modificar o cancelar caduca a los cinco
minutos. Caducar una propuesta no borra la conversación ni la referencia.
Se limita la frecuencia por teléfono y se deduplican reintentos de Twilio con
`MessageSid`. Los cambios se vuelven a validar y comprueban la versión de la
reserva antes de ejecutarse.

## Selección de la reserva

La reserva objetivo nunca la decide Gemini: el modelo interpreta la intención
y los valores nuevos, mientras el backend selecciona de forma determinista. La
prioridad es código escrito literalmente por el cliente, reserva del último
comprobante, reserva fijada por el flujo, única reserva activa y, cuando el
cliente dice «la última», la creada más recientemente. Si quedan varias sin una
referencia fiable, el chatbot muestra fecha, hora, ubicación y código y pide
que se elija una. Una hora o fecha solicitada para el cambio nunca sirve para
saltar a otra reserva.

Al enviar un comprobante nuevo se eliminan el flujo y el historial anteriores.
Las propuestas de modificación muestran los datos actuales y el código de la
reserva objetivo. Durante una propuesta se pueden consultar esos datos o el
número de reservas activas sin confirmar ni perder la propuesta.

## Regresiones y diagnóstico

El simulador `AlchifyRealtimeTest` registra por turno el `MessageSid`, la
intención, el identificador de reserva y la fuente de selección. Declara fallo
crítico si el objetivo cambia en un flujo, si continúa una selección ambigua,
si escribe sin confirmación o si toca una reserva de otro teléfono.
