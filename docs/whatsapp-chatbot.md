# Chatbot de WhatsApp

## Ubicación del código

El subsistema conversacional está concentrado en `Restaurantes/RestaurantesBackend/alchify/whatsapp_chatbot/`:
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
2. Crear y aprobar en Twilio el template de utilidad descrito abajo.
3. Configurar estas variables en el servicio del restaurante:

```dotenv
WHATSAPP_ENABLED=true
WHATSAPP_CHATBOT_ENABLED=true
GEMINI_WHATSAPP_MODEL=gemini-3.5-flash
GEMINI_WHATSAPP_LOCATION=eu
TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT=HX...
```

Al arrancar en producción, el backend rechaza una configuración con el chatbot
activo si falta el sender o WhatsApp está deshabilitado. El SID de
comprobantes de reservas es `TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT`. Para desactivarlo basta
con `WHATSAPP_CHATBOT_ENABLED=false`; el webhook original vuelve a usarse sin
otros cambios.

## Template de comprobante

Debe registrarse como template de utilidad y mantener exactamente ocho
variables:

```text
Hola {{1}}. Tu reserva en {{2}} está confirmada.

Fecha: {{3}}
Hora: {{4}}
Número de personas: {{5}}
Código de reserva: {{6}}
Ubicación: {{7}}

{{8}}

Gracias por tu reserva.
```

El backend utiliza exclusivamente `TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT`,
para el comprobante de reserva, también si se desactiva temporalmente la conversación del chatbot. Sin SID se
conserva el envío de texto directo, sujeto a las restricciones de WhatsApp.
La variable anterior se elimina del entorno al guardar desde Infraestructura
o en el siguiente despliegue habitual; no se copia su valor al SID vigente.

La variable `8` contiene `Hemos apuntado: {observaciones}` seguido de la ayuda
habitual, o solo la ayuda cuando no hay observaciones. Se construye sin IA a
partir de los datos guardados; se envía siempre, aunque el chatbot esté apagado.
Twilio usa los ejemplos de aprobación como valores predeterminados si se omite
una variable. Por eso el backend exige todas las variables, con contenido no
vacío, y nunca confía en esos ejemplos. Normaliza saltos de línea, tabulaciones
y espacios en las variables antes del envío. La separación entre observaciones
y ayuda dentro de `8` es un espacio: una nueva separación de párrafos requeriría
cambiar el cuerpo fijo y aprobar otra plantilla.

El contrato vigente corresponde a `confirmacion_reserva_observaciones`
(`HX800a2fdcf1c511ea2de6eecf0af17619`). Las plantillas históricas de siete
variables no son compatibles con este envío. No requieren borrado en Twilio,
pero no deben configurarse como comprobante actual.

La cola conserva las observaciones del evento que originó cada mensaje. Para
mensajes antiguos sin ese campo en su payload, recupera la instantánea del
evento original, sin leer las observaciones actuales de otra versión de la reserva.
Cambiar exclusivamente observaciones sigue sin reenviar un comprobante.

## Auditoría de plantillas antes de publicar

Desde `Restaurantes/RestaurantesBackend`, con permisos de lectura de Cloud Run,
Secret Manager y Twilio:

```powershell
python -m scripts.audit_whatsapp_templates --cloud-run-service alchify-artesa-ferrol --project alchify
python -m scripts.audit_whatsapp_templates --cloud-run-service alchify-alchi-burger --project alchify
```

La herramienta solo consulta configuración y Content Templates. Contrasta las
variables del cuerpo y sus defaults para reservas (8), cancelación (2),
aceptaciones de pedidos (4) y los otros cuatro avisos de pedidos (3). Imprime el
cuerpo y el significado esperado de cada posición para revisar también su orden.
Una discrepancia o un error del proveedor devuelve código de salida 1. Un SID
ausente aparece como `missing`, nunca como validado; `--require-all` hace que
también falle por ausencias. Sin `--cloud-run-service` utiliza la configuración
local. No envía mensajes, escribe configuración ni imprime credenciales.

La validación del transporte usa estos contratos sin consultar Twilio en cada
envío: rechaza variables omitidas, adicionales, nulas, vacías o de más de 1600
caracteres antes de contactar con el proveedor. El SID remoto debe auditarse
cuando se configure o cambie: esta validación local no descubre por sí sola
un cambio del cuerpo aprobado en Twilio.

## Alcance y seguridad

El número remitente es la identidad de la conversación. Solo se consultan
reservas activas del mismo restaurante y teléfono. El agente Gemini de producción usa herramientas para consultar y preparar
operaciones; sus escrituras pasan siempre por servicios validados. Los intérpretes
inyectados del flujo antiguo se conservan para compatibilidad con pruebas, no
describen el agente productivo. El modelo no ejecuta SQL directamente. Las modificaciones y cancelaciones naturales requieren resumen y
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

El simulador `Restaurantes/RestaurantesRealtimeTest` registra por turno el `MessageSid`, la
intención, el identificador de reserva y la fuente de selección. Declara fallo
crítico si el objetivo cambia en un flujo, si continúa una selección ambigua,
si escribe sin confirmación o si toca una reserva de otro teléfono.


## Pedidos por conversación

En `complete`, con una modalidad activa, el agente puede consultar la carta,
preparar y confirmar pedidos de recogida/domicilio. Comparte `ServicioPedidos`
con voz, conservando sesión y transacción propias de WhatsApp. Los borradores
no se mezclan con los de reservas; un teléfono alternativo solo cambia contacto.

Los productos deben estar activos y habilitados para pedidos en BD. El backend
calcula el importe, aplica el mínimo `ORDERS_MIN_TOTAL_EUR` y cocina actual, y
requiere resumen y confirmación en un turno posterior. El resumen completo se
conserva en la outbox, dividido si es largo; no se marca presentado hasta que
todos los fragmentos hayan sido aceptados para envío. Sesión, deduplicación de
`MessageSid`, pedido y respuestas se guardan de forma transaccional.

Las seis plantillas de pedidos son distintas del comprobante de reservas. No
hacen falta para que el cliente inicie una conversación y reciba resumen y
acuse de registro dentro del canal de atención; sí para los avisos de estado
WhatsApp habilitados. Se puede probar con los cuatro avisos apagados. Si hay
aceptación automática, canal WhatsApp y mismo destinatario, se evita duplicar el
acuse y la aceptación; con SMS o contacto distinto se mantienen sus funciones.

Después de registrar no se ofrece modificación/cancelación del pedido. La
aceptación del restaurante y el final se gestionan en la app. Ver [Pedidos](pedidos.md)
y [pruebas](pruebas.md). El despacho periódico sigue siendo necesario aunque el
webhook intente enviar inmediatamente después del commit.

Los modelos/regiones anteriores son defaults de `Config` a esta revisión;
Compose puede declarar otros. Comprobar el entorno efectivo antes de atribuir
un modelo o región a una conversación real.
