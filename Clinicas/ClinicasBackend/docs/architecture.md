# Arquitectura y alcance de la copia

## Sistema de origen inspeccionado

- RestaurantesBackend es FastAPI, con entrada `alchify.telephony.server:app`. Integra API autenticada, Twilio Voice/Media Streams, Gemini Live, WhatsApp, persistencia y readiness. El código inspeccionado coincide con la imagen de referencia `3c75727`.
- El workflow de restaurantes publica una imagen y enumera destinos Cloud Run por restaurante. Cada revisión fija RESTAURANT_ID. PostgreSQL se comparte entre restaurantes; filtros ORM, filtros explícitos y FKs compuestas separan sus datos. RLS está desactivada.
- AlchifyAdministrador es Next.js y opera PostgreSQL directamente desde servidor. También gestiona Cloud Run/Storage y es propietario de Checkout, webhooks y operaciones Stripe. Por eso no basta con trasladar las variables BILLING_* para que clínicas pueda usar el panel actual.
- AlchifyAplicacion/Web es Expo universal. Enruta usuario y sesión a un backend específico; sus contratos de tipos y pantallas siguen siendo de restaurantes.
- AlchifyWeb es Next.js y ofrece marketing/demostraciones. Los frontends se publican mediante Vercel Git; el backend utiliza GitHub Actions.
- RestaurantesRealtimeTest es un simulador separado. Restringe su PostgreSQL desechable a localhost y nombres test/pytest. No se ha adaptado ni conectado a clínicas.

## Qué se copia y qué cambia

Se copian como módulos propios auth, seguridad, audio/turnos, precalentamiento, cliente/sesión Gemini, Twilio, diagnóstico/historial, transporte SMS/WhatsApp, notificaciones/push, medición comercial y ledger/conciliación. Los módulos nuevos no importan el paquete de restaurantes.

Se sustituye el dominio por citas: clínica, agenda/horarios, excepciones, paciente identificado por teléfono, propuestas y operaciones idempotentes. Las tablas de inventario y las referencias CoverManager no forman parte de la nueva metadata. Los modelos comunes cambian sus referencias de tenant y cita; la migración inicial es una instantánea SQL congelada, independiente del historial Alembic de restaurantes.

El flujo de voz conserva `/voice` → `/media` → Gemini Live, control de audio y turnos, herramientas de citas y cierre/transferencia por `/voice/post-stream`. Las herramientas validan argumentos, resumen/propuesta, turno posterior, aceptación explícita, identidad y versión antes de escribir. La agenda se bloquea de forma transaccional por clínica.

WhatsApp conserva sesiones PostgreSQL y MessageSid. Un claim breve serializa mensajes de un teléfono sin mantener bloqueos SQL mientras Gemini responde. Las herramientas usan el mismo servicio de citas y las mismas reglas de confirmación. Las respuestas y un máximo de ocho turnos se conservan en la sesión de 24 horas.

Una operación de cita confirma cita, evento, auditoría y outbox en la misma transacción. La entrega sucede después del commit y puede reintentarse desde el job de notificaciones. Las mediciones/costes fallidos no bloquean llamadas ni citas. Las tarifas del bootstrap proceden de las migraciones del backend original y mantienen su fecha/procedencia.

## Recursos y despliegue

Una clínica por revisión (`CLINIC_ID`), imagen común de clínicas y base lógica propia `alchify_clinics`. Se reutiliza la instancia SQL y cuentas de proveedores; se separan usuario SQL, bucket, números, plantillas, sesiones y secretos de aplicación. Los contextos y registros de pacientes no se copian del origen.

El entorno local utiliza PostgreSQL 55434 y API 8082, con PostgreSQL de pruebas aparte en 55435. El despliegue futuro tiene un workflow manual, imagen/job de Alembic, bootstrap administrativo y jobs/Scheduler de economía y notificaciones. El procedimiento está preparado; no constituye verificación de infraestructura cloud real.

Las interfaces y el propietario de pagos siguen fuera de esta entrega. La API, los acuerdos locales, medición, agenda y canales pueden funcionar sin ellos. El contexto dental real, los remitentes y las plantillas se configuran durante la prueba de integración solicitada.

## Separación respecto a la evolución de restaurantes

La referencia de origen anterior es la instantánea de copia, no la versión
actual del backend de restaurantes. Los pedidos, su carta estructurada y
`ORDERS_*` pertenecen exclusivamente a restaurantes. No actualizar el catálogo
de clínicas copiando el JSON actual del otro sector ni ejecutar sus migraciones
sobre la BD lógica de clínicas. Su head propio sigue definido por Alembic/Config.
