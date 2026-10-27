# Alchify Clínicas Backend

Backend independiente basado en el código de restaurantes (referencia `3c75727`). Una imagen de clínicas por sector, un servicio por clínica, una agenda por clínica y una base lógica PostgreSQL compartida exclusivamente por clínicas. No importa el paquete de restaurantes.

## Qué incluye

FastAPI, citas, auth JWT/sesiones rotatorias, Twilio Voice/Media Streams, Gemini Live (Vertex o Gemini API), WhatsApp conversacional, SMS/WhatsApp con respaldo, transferencia a recepción, documentos locales/GCS, horarios y excepciones, historial, métricas/analítica, avisos/push, outbox, consumo, planes y costes con conciliación. No hay inventario de mesas, zonas o comensales.

El panel, la aplicación y la web existentes siguen conectados a restaurantes. Swagger y la API permiten operar clínicas sin esas interfaces. Los cobros Stripe siguen siendo responsabilidad del futuro panel; el puente está conservado pero desconectado.

## Configuración y referencia

Lee [la matriz completa](docs/environment-matrix.md). Documenta la instantánea de origen usada para la copia (92 opciones y 88 variables observadas entonces), no el catálogo actual de restaurantes. Clínicas conserva su propio catálogo y no hereda las 15 variables de pedidos. El JSON incluye consumidores por archivo. No contiene secretos ni destinos del restaurante.

Se conservan Leda, silencio 1400 ms, respuesta 14 s, intervención máxima 30 s, audio incomprensible 18 s, precalentamiento 1,25/30 s, IE1/Dublín y modelos/regiones observados. `SALUDO_GRABACION=true` significa saludo dinámico; con `false` se necesita un WAV registrado. Los recursos de ejemplo son ficticios y deberán sustituirse por el contexto real.

## Arranque local (PowerShell)

Para probar la clínica del ejemplo con voz, sigue [Primera llamada Clínica
Alchify](docs/clinica-alchify-call.md). Incluye contexto propio de Alchify, carga del
perfil, credenciales Google en Docker y arranque automático de ngrok:

```powershell
.\scripts\start_clinica_alchify.ps1
```

El siguiente arranque genérico usa datos ficticios; el script anterior carga el
perfil específico en una identidad local independiente `clinica-alchify`.

Desde esta carpeta:

```powershell
Copy-Item .env.example .env
# Edita .env: INITIAL_APP_PASSWORD (10+ caracteres), APP_JWT_SECRET e INTERNAL_DISPATCH_SECRET.
# Para probar solo la API: MESSAGE_CHANNEL=none y WHATSAPP_CHATBOT_ENABLED=false.
docker compose up --build -d
```

Compose espera PostgreSQL, ejecuta Alembic y después el bootstrap explícito antes de iniciar el backend. PostgreSQL queda en localhost:55434 y la API en http://localhost:8082/docs. El volumen es exclusivo de clínicas. No se ejecuta DDL desde Uvicorn.

Para trabajar con Python fuera de Docker:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
docker compose up -d postgres
alembic upgrade head
python scripts/bootstrap_clinic.py
uvicorn alchify_clinics.telephony.server:app --host 127.0.0.1 --port 8082
```

## Uso de la API

Inicia sesión con `POST /api/v1/auth/login` y el usuario/contraseña definidos en `INITIAL_APP_*`. Para Swagger utiliza `client_type=native`, copia `access_token` y pulsa Authorize. JWT, cookie `alchify_clinics_refresh` y usuarios son propios; el token verifica `clinic_id`.

- `GET/POST /api/v1/citas`, `GET/PATCH /api/v1/citas/{id}` y `POST .../{id}/cancelacion`.
- Las escrituras requieren `Idempotency-Key`; los cambios y cancelaciones requieren la versión leída. Una cita ocupa todo su intervalo. Las citas contiguas son válidas.
- `POST .../{id}/aceptacion` o `/rechazo` gestiona solicitudes pendientes; la política está desactivada inicialmente.
- `GET /api/v1/disponibilidad?fecha=YYYY-MM-DD`, `GET/PUT /api/v1/horario`, `GET /api/v1/ajustes`, `PUT /api/v1/ajustes/clinica`.
- `/api/v1/documentos`, `/historial/llamadas`, `/analitica`, `/notificaciones`, `/cuenta/plan`, `/cuenta/consumo` y `/economia`.
- `/internal/v1/notificaciones/despachar` y `/internal/v1/economia/reconciliar` exigen el secreto interno. Nunca uses el JWT del personal como secreto del Scheduler.

Sin plan configurado las consultas de plan/consumo devuelven `plan_no_configurado`; citas y canales siguen operativos. Para probar un acuerdo local ficticio, sin Stripe:

```powershell
python scripts/configure_plan.py examples/plan.example.json
```

El bootstrap carga las tarifas de referencia versionadas del backend original; no son precios actuales consultados al proveedor. Los costes distinguen estimaciones y valores reconciliados. Las tarifas se actualizan explícitamente con `scripts/configure_pricing.py`; el seed no sobrescribe tarifas existentes.

## Pruebas automáticas

```powershell
docker compose --profile test up -d postgres-test
$env:TEST_DATABASE_URL='postgresql+psycopg://clinics:clinics_local@127.0.0.1:55435/alchify_clinics_test'
python -m pytest -q
```

Ejecuta pytest desde esta carpeta, no desde la raíz del monorepo. La fixture rechaza hosts remotos y bases sin test/pytest, migra el esquema y limpia únicamente esa base desechable. Los proveedores se simulan: no hay llamadas ni mensajes reales.

## Voz y WhatsApp reales con ngrok

Para la clínica ya preparada, usa [la guía específica](docs/clinica-alchify-call.md).
Lo siguiente describe la configuración general para otros perfiles.

Configura en el archivo local las credenciales de las cuentas existentes y números/plantillas dedicados a clínicas. ADC se usa con Vertex; nunca se incluye en la imagen. Para ejecución Python local: `gcloud auth application-default login` antes de la prueba solicitada. En Docker, monta el ADC local en solo lectura con un override privado y fija `GOOGLE_APPLICATION_CREDENTIALS` a su ruta dentro del contenedor.

```powershell
ngrok http 8082
```

Fija `TELEFONIA_PUBLIC_HOST` al host HTTPS asignado y recrea el backend. Webhooks POST del número de pruebas: `/voice` y `/whatsapp/reply`. Media Streams usa `/media`; los callbacks son `/voice/post-stream`, `/voice/transfer-status` y `/twilio/message-status`. No cambies los webhooks de los números de restaurantes.

La plantilla WhatsApp de confirmación de clínicas tiene cinco variables: nombre, clínica, fecha, hora y código. Cancelación usa nombre y clínica. Los SID de restaurantes de siete variables no son compatibles. Fuera del Sandbox, configura plantillas aprobadas antes de iniciar comprobantes fuera de la ventana de atención.

Prueba: consulta informativa, disponibilidad, cita con resumen y aceptación en turno posterior, cambio, cancelación, comprobante y transferencia aceptada. Verifica también una petición rechazada y un fallo de envío: la cita confirmada debe persistir. No se guardan audios. `LOG_CALL_CONTENT` conserva su control del diagnóstico y el historial se almacena en la base privada de clínicas.

## Publicación futura

Lee [cloud-run.md](docs/cloud-run.md). Incluye alta inicial, imágenes, migración separada, bootstrap, servicio, jobs/Scheduler y workflow manual independiente. La preparación inicial no ejecutó un despliegue remoto. Comprobar Cloud Run para conocer el estado operativo actual; este README no mantiene una instantánea viva.
