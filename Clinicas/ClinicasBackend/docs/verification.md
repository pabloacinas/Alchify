# Verificación realizada

> Registro histórico de las comprobaciones de preparación de clínicas. Sus recuentos,
> contenedores y túneles no acreditan el estado actual del equipo ni un despliegue
> remoto. Para volver a verificar, ejecutar los comandos del README con base local
> desechable. Los cambios de pedidos de restaurantes no se copian a clínicas.

- `python -m pytest -q`: **82 passed**, sobre PostgreSQL 16 local desechable `alchify_clinics_test`. Incluye migración inicial desde cero, bootstrap idempotente, auth/API, agenda concurrente voz/WhatsApp, versiones/idempotencia, calendario/DST, propuestas/confirmación, sesiones WhatsApp simuladas, planes/consumo/cancelación local, auditoría, outbox y fallos de envío; además de pruebas copiadas de sesión de audio, precalentamiento, diagnóstico y medición.
- Tras sanear los identificadores de proveedor en el catálogo/ejemplos: comprobaciones específicas de catálogo/perfil **2 passed**. No cambió la lógica de runtime.
- Alembic: `clinic_0001 (head)`. Compose ejecutó correctamente la imagen de migración sobre otra base local limpia y el bootstrap administrativo separado.
- Imágenes runtime y migración construidas. `docker compose up --build -d` completado; backend y PostgreSQL saludables.
- Prueba HTTP contra Docker: readiness, login con credenciales privadas locales, creación, cambio, cancelación de una cita ficticia y consulta de documentos. No se invocaron proveedores externos.
- PowerShell de aprovisionamiento analizado sintácticamente; YAML del workflow parseado; Ruff F821 y `git diff --check` sin errores. No se ha ejecutado el workflow remoto ni aprovisionamiento cloud.
- Escaneo de patrones de credenciales de proveedor en archivos entregables sin hallazgos. `.env` está ignorado y excluido de las imágenes. Restaurantes y los tres frontends no tienen cambios de archivos rastreados.

Advertencias de dependencias observadas: deprecación de httpx en el TestClient actual y de audioop a partir de Python 3.13. El runtime está fijado a Python 3.11, como el origen.

## Pendiente de integración real

Números/remitentes/plantillas y credenciales de Twilio; llamada y WhatsApp reales,
audio perceptual, comprobantes y transferencia; permisos, jobs/Scheduler y
publicación en Cloud Run. No se han iniciado sesiones Gemini ni llamadas de pago.
Stripe permanece desconectado hasta adaptar el propietario de pagos.

## Preparación Clínica Dental Alchify (16/10/2026)

- Contexto ficticio propio: cuatro documentos, prompt e
  instrucciones de la clínica; horarios estructurados 10–14 y 16–21 de lunes
  a viernes, citas locales de 30 minutos. Identidad y políticas definidas en el contexto.
- Perfil `clinica-alchify` aplicado dos veces sin duplicar recursos ni usuarios.
  Conserva los datos de `clinica-demo` en su identidad anterior; no copia pacientes.
- `python -m pytest -q`: **90 passed** en PostgreSQL local desechable. Nuevas
  comprobaciones de carga del perfil, integridad, paths, agenda, tenant,
  rechazo de token vacío en HTTP/WebSocket y TwiML firmado con host público.
- Imágenes runtime y migración reconstruidas; migración y bootstrap separados
  completados. Backend de clínicas activo en localhost:8082 con recursos de este
  perfil y ADC montado en solo lectura. Renovación real de credenciales Google
  dentro de Docker completada sin invocar Gemini.
- Controlador Live construido contra el contexto activo con cliente Gemini
  simulado: prompt y herramientas correctos, sin abrir sesión del proveedor.
- Ngrok activo hacia 8082, API local del agente en 4042, captura HTTP desactivada;
  readiness público comprobado. URL actual en `local-call.private.json`.
- Login y listado de documentos por HTTP real completados. `/voice` devuelve
  503 local y públicamente mientras no se configure Twilio; las pruebas con
  token simulado verifican que una firma correcta devuelve el TwiML esperado.
- Archivos privados ignorados y excluidos de imágenes. Escaneo de credenciales
  de proveedor en entregables sin coincidencias. Launcher PowerShell analizado
  sintácticamente, Ruff y `git diff --check` correctos. Restaurantes y frontends
  siguen sin cambios rastreados.

Usuario local activo: `clinica-alchify`; contraseña en `INITIAL_APP_PASSWORD`
del `.env` privado. Mensajería, chatbot y transferencia desactivados en este
perfil inicial. Sigue [la guía de llamada](clinica-alchify-call.md) para añadir
las credenciales de Twilio y configurar el número de pruebas. La agenda pertenece exclusivamente a Clínica Dental Alchify y es local.
