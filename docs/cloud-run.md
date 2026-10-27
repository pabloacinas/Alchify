# Despliegue en Cloud Run y Cloud SQL

Esta guía no ejecuta ni crea recursos automáticamente. Los comandos son una
plantilla para PowerShell y deben completarse con los identificadores reales.

Para incorporar un restaurante al proyecto existente usa
[alta-nuevo-cliente.md](alta-nuevo-cliente.md); para publicar código, usa
[build.md](build.md). Los límites de esta plantilla no representan necesariamente
los servicios desplegados: una copia debe conservar la configuración real del
origen, no sustituirla por estos valores de ejemplo.

## Arquitectura

- Cloud Run Service: FastAPI, reservas/pedidos, Twilio Voice/Media Streams, chatbot WhatsApp y API del personal.
- Cloud Run Job de migraciones: únicamente Alembic cuando cambia el esquema.
- Cloud Run Job económico por restaurante: conciliación diaria vía Scheduler.
- Cloud Scheduler de notificaciones por restaurante: POST al dispatcher cada minuto, independiente del Job económico.
- Cloud SQL PostgreSQL 16: persistencia operativa.
- Variables de entorno de Cloud Run: contraseñas, tokens y claves privadas.
- Cuenta de servicio: ADC para Vertex AI, sin archivos JSON en Cloud Run.

El modelo de texto predeterminado es `gemini-3.5-flash-lite`. El modelo Live se
mantiene en `gemini-live-2.5-flash-native-audio`.

## 1. Variables de trabajo

```powershell
$ProjectId = "alchify"
$Region = "europe-southwest1"
$Repository = "alchify"
$Service = "alchify-alchi-burger"
$MigrationJob = "alchify-migrate-economics"
$SqlInstance = "alchify-database"
$Tag = "v1"

$RuntimeSaName = "alchify-runtime"
$MigrationSaName = "alchify-migrate"
$RuntimeSa = "$RuntimeSaName@$ProjectId.iam.gserviceaccount.com"
$MigrationSa = "$MigrationSaName@$ProjectId.iam.gserviceaccount.com"
$Registry = "${Region}-docker.pkg.dev/$ProjectId/$Repository"
```

## 2. Proyecto y APIs

```powershell
gcloud auth login
gcloud config set project $ProjectId
gcloud config set run/region $Region

gcloud services enable `
  run.googleapis.com `
  sqladmin.googleapis.com `
  artifactregistry.googleapis.com `
  secretmanager.googleapis.com `
  aiplatform.googleapis.com `
  cloudbuild.googleapis.com
```

## 3. Artifact Registry y cuentas de servicio

```powershell
gcloud artifacts repositories create $Repository `
  --repository-format=docker `
  --location=$Region

gcloud auth configure-docker "${Region}-docker.pkg.dev"

gcloud iam service-accounts create $RuntimeSaName `
  --display-name="Alchify Cloud Run runtime"

gcloud iam service-accounts create $MigrationSaName `
  --display-name="Alchify database migrations"

gcloud projects add-iam-policy-binding $ProjectId `
  --member="serviceAccount:$RuntimeSa" `
  --role="roles/cloudsql.client"

gcloud projects add-iam-policy-binding $ProjectId `
  --member="serviceAccount:$RuntimeSa" `
  --role="roles/aiplatform.user"

gcloud projects add-iam-policy-binding $ProjectId `
  --member="serviceAccount:$MigrationSa" `
  --role="roles/cloudsql.client"
```

Conceder `roles/secretmanager.secretAccessor` por secreto, no globalmente, a la
cuenta que lo consuma.

## 4. Cloud SQL

Crear desde Cloud SQL en la consola:

1. PostgreSQL 16 en `europe-southwest1`.
2. Crear la base `alchify` y el usuario `alchify`.
3. Activar backups, point-in-time recovery y protección contra eliminación.
4. Para pruebas se puede usar disponibilidad zonal; para producción valorar HA.
5. No añadir redes autorizadas si se usa la integración de Cloud Run.

Obtener el connection name:

```powershell
$ConnectionName = gcloud sql instances describe $SqlInstance `
  --format="value(connectionName)"
```

Para una base nueva puede fijarse UTC como zona de salida en Cloud SQL Studio.
El backend y el administrador también fijan UTC en sus propias conexiones.
Este ajuste no transforma los instantes almacenados:

```sql
ALTER DATABASE alchify SET timezone TO 'UTC';
```

La aplicación construye la conexión por el socket
`/cloudsql/PROJECT:REGION:INSTANCE` a partir de:

- `DB_USER`
- `DB_PASSWORD`
- `DB_NAME`
- `INSTANCE_CONNECTION_NAME`

`DATABASE_URL` sigue teniendo prioridad para desarrollo local y compatibilidad.

## 5. Credenciales como variables de entorno

Este proyecto no utiliza Secret Manager. Las contraseñas, tokens y claves se
configuran directamente como variables de entorno de cada revisión de Cloud
Run. No se incluyen sus valores en archivos versionados, documentación ni logs.
Al rotar una credencial, actualizar la variable de entorno en una nueva revisión
y verificarla antes de retirar la credencial anterior del proveedor externo.

## 6. Variables normales del servicio

Configuración base recomendada:

```text
APP_ENV=production
ALCHIFY_MODE=complete
DB_USER=alchify
DB_NAME=alchify
INSTANCE_CONNECTION_NAME=PROJECT:REGION:INSTANCE
RESTAURANT_TIMEZONE=Europe/Madrid
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=2
DB_POOL_TIMEOUT=10
DB_POOL_RECYCLE=1800

GCP_PROJECT_ID=PROJECT_ID
GEMINI_TEXT_LOCATION=eu
GEMINI_LIVE_LOCATION=europe-southwest1
GEMINI_TEXT_MODEL=gemini-3.5-flash-lite
GEMINI_LIVE_MODEL=gemini-live-2.5-flash-native-audio
GEMINI_LIVE_PROVIDER=vertex
GEMINI_LIVE_LANGUAGE=es-ES
GEMINI_LIVE_VOICE=Umbriel

MESSAGE_CHANNEL=whatsapp
ALCHIFY_MODE=complete
TWILIO_ACCOUNT_SID=AC...
TWILIO_VOICE_ACCOUNT_SID=AC...
TWILIO_VOICE_REGION=us1
TWILIO_VOICE_EDGE=
TWILIO_VOICE_API_KEY_SID=
TWILIO_VOICE_API_KEY_SECRET=
TWILIO_SMS_FROM_NUMBER=+...
TWILIO_WHATSAPP_FROM_NUMBER=+...
TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT=HX...
TWILIO_VALIDATE_SIGNATURES=true
SMS_ENABLED=true
WHATSAPP_ENABLED=true
SMS_DEFAULT_COUNTRY_CODE=+34
WHATSAPP_DEFAULT_COUNTRY_CODE=+34

RESTAURANT_NAME=Alchi Burger
ASSISTANT_NAME=Alchi
RESTAURANT_CONTACT_EMAIL=admin@alchify.co
# Sobrescribe la duración base de PostgreSQL para esta revisión del servicio.
# Alternativa equivalente y más precisa:

AUTH_ACCESS_MINUTES=15
AUTH_REFRESH_HOURS=12
AUTH_COOKIE_SECURE=true
CORS_ALLOWED_ORIGINS=https://app.alchify.co
VAPID_PUBLIC_KEY=
VAPID_SUBJECT=mailto:admin@alchify.co
DEBUG_RESERVAS=false
LOG_CALL_CONTENT=false
TRANSFER_TIMEOUT_SECONDS=25
COLGAR_LLAMADA=false
```

`GEMINI_LIVE_VOICE`, `SALUDO_GRABACION`, `TWILIO_TRANSFER_PHONE_NUMBER` y
`CALL_TRANSFER_ENABLED` actúan como valores iniciales. Cuando el restaurante
guarda Ajustes → Asistente, los cuatro valores quedan registrados en Cloud SQL
para ese tenant y tienen prioridad en las nuevas llamadas. El modo de saludo
grabado exige un recurso WAV registrado y legible.

TWILIO_ACCOUNT_SID/TWILIO_AUTH_TOKEN siguen siendo las credenciales generales
usadas por webhooks, SMS y WhatsApp. Si Programmable Voice procesa las llamadas
fuera de US1, configura además las variables TWILIO_VOICE_*. Para Ireland:

```text
TWILIO_VOICE_REGION=ie1
TWILIO_VOICE_EDGE=dublin
TWILIO_VOICE_ACCOUNT_SID=AC...
TWILIO_VOICE_API_KEY_SID=SK...
TWILIO_VOICE_API_KEY_SECRET=...
```

El reconciliador consulta primero la Processing Region configurada y conserva
US1 como fallback para llamadas históricas. La API Key debe existir en la
región objetivo; una API Key de US1 no sirve como credencial IE1.

Un restaurante integrado con CoverManager usa:

```text
ALCHIFY_MODE=integrated
INTEGRATED_PROVIDER=covermanager
COVERMANAGER_TRANSPORT=http
COVERMANAGER_RESTAURANT_SLUG=slug-asignado-por-covermanager
COVERMANAGER_API_KEY=VALOR_CONFIGURADO_FUERA_DEL_REPO
```

`mock` solo se admite en desarrollo. Antes de activar `integrated` deben
resolverse las solicitudes de confirmación manual pendientes y las reservas locales futuras;
el cambio de modo no migra reservas. No activar el transporte `http` hasta
haber validado con CoverManager permisos, campos obligatorios, token/ID,
estados, paginación, zonas, notificaciones e idempotencia para ese restaurante.

No configurar `GOOGLE_APPLICATION_CREDENTIALS`: el SDK usa la cuenta de
servicio del runtime. Cloud Run proporciona `PORT` automáticamente.

## 7. Imágenes

Desde `Restaurantes/RestaurantesBackend`:

```powershell
docker build -f Dockerfile -t "${Registry}/alchify-backend:$Tag" .
docker build -f Dockerfile.migrate -t "${Registry}/alchify-migrate:$Tag" .
docker push "${Registry}/alchify-backend:$Tag"
docker push "${Registry}/alchify-migrate:$Tag"
```

## 8. Job de migración

`Dockerfile.migrate` ejecuta únicamente `alembic upgrade head`. El bootstrap
del restaurante y su usuario se aplican por separado; el Job global no se
ejecuta una vez por restaurante.

```powershell
gcloud run jobs deploy $MigrationJob `
  --image="${Registry}/alchify-migrate:$Tag" `
  --region=$Region `
  --service-account=$MigrationSa `
  --set-cloudsql-instances=$ConnectionName `
  --set-env-vars="DB_NAME=alchify,DB_USER=alchify,INSTANCE_CONNECTION_NAME=$ConnectionName,DB_PASSWORD=VALOR_CONFIGURADO_FUERA_DEL_REPO" `
  --tasks=1 `
  --parallelism=1 `
  --max-retries=0 `
  --task-timeout=10m

gcloud run jobs execute $MigrationJob --region=$Region --wait
```

No desplegar la revisión web si el Job falla.

## 9. Servicio Cloud Run

Configura tenant, bucket, conexión y credenciales antes de la primera revisión.
No despliegues una imagen sin su entorno para completarlo después. El comando
siguiente es una plantilla y requiere incorporar la configuración completa de
[alta-nuevo-cliente.md](alta-nuevo-cliente.md).

```powershell
gcloud run deploy $Service `
  --image="${Registry}/alchify-backend:$Tag" `
  --region=$Region `
  --service-account=$RuntimeSa `
  --allow-unauthenticated `
  --add-cloudsql-instances=$ConnectionName `
  --port=8080 `
  --cpu=1 `
  --memory=1Gi `
  --concurrency=4 `
  --min-instances=0 `
  --max-instances=3 `
  --timeout=3600 `
  --no-use-http2
```

Credenciales configuradas como variables de entorno del servicio:

```text
DB_PASSWORD=VALOR_CONFIGURADO_FUERA_DEL_REPO
APP_JWT_SECRET=VALOR_CONFIGURADO_FUERA_DEL_REPO
INTERNAL_DISPATCH_SECRET=VALOR_CONFIGURADO_FUERA_DEL_REPO
TWILIO_AUTH_TOKEN=VALOR_CONFIGURADO_FUERA_DEL_REPO
TWILIO_TRANSFER_PHONE_NUMBER=VALOR_CONFIGURADO_FUERA_DEL_REPO
VAPID_PRIVATE_KEY=VALOR_CONFIGURADO_FUERA_DEL_REPO
EXPO_ACCESS_TOKEN=VALOR_CONFIGURADO_FUERA_DEL_REPO
# Sólo si GEMINI_LIVE_PROVIDER=gemini_api:
GEMINI_API_KEY=VALOR_CONFIGURADO_FUERA_DEL_REPO
```

Omitir las variables de funciones no utilizadas. La validación de producción
impide arrancar con JWT/dispatcher locales, cookies inseguras o credenciales
obligatorias ausentes. Las firmas Twilio se activan por defecto en producción,
pero el código permite desactivarlas expresamente: comprobar el valor efectivo.

Configurar checks desde la consola:

- startup HTTP: `/health/ready`, timeout 3 s, periodo 5 s;
- liveness HTTP: `/health/live`;
- readiness HTTP: `/health/ready`, si la función está disponible en la región.

Una instancia puede abrir hasta `DB_POOL_SIZE + DB_MAX_OVERFLOW` conexiones. Con
los valores anteriores y tres instancias, el máximo teórico del servicio es 21,
más migraciones y administración.

## 10. Twilio y clientes

Obtener la URL:

```powershell
$ServiceUrl = gcloud run services describe $Service `
  --region=$Region `
  --format="value(status.url)"
```

En Twilio configurar mediante POST:

- Voice webhook: `$ServiceUrl/voice`
- WhatsApp incoming message: `$ServiceUrl/whatsapp/reply`

El backend valida `X-Twilio-Signature`, incluido el handshake de `/media`.

Actualizar el enrutamiento multi-restaurante del frontend mediante la lista
completa `EXPO_PUBLIC_RESTAURANTS_JSON`, como explica la guía de alta.
`EXPO_PUBLIC_API_URL` solo configura el destino de Alchi Burger en la lista
incorporada:

```text
EXPO_PUBLIC_API_URL=https://URL-DEL-SERVICIO
```

El origen de la app (por ejemplo, `https://app.alchify.co`) debe aparecer en
`CORS_ALLOWED_ORIGINS`; esa variable no es una lista de URLs de backend.
Producción debe usar `AUTH_COOKIE_SECURE=true`.

El domain mapping directo de Cloud Run no está disponible en todas las regiones.
Para `api.alchify.co` desde Madrid se puede usar inicialmente `run.app` o añadir
después un balanceador HTTPS externo con serverless NEG y certificado gestionado.

## 11. Verificación y cambios posteriores

```powershell
Invoke-RestMethod "$ServiceUrl/health/live"
Invoke-RestMethod "$ServiceUrl/health/ready"
gcloud run services logs read $Service --region=$Region --limit=100
```

Para cambiar una variable normal sin reconstruir la imagen:

```powershell
gcloud run services update $Service `
  --region=$Region `
  --update-env-vars="GEMINI_LIVE_VOICE=Umbriel,MESSAGE_CHANNEL=whatsapp"
```

Para probar Gemini Developer API con un modelo verificado en el proyecto, define
`GEMINI_API_KEY` como variable de entorno de la revisión y actualiza:

```powershell
gcloud run services update $Service `
  --region=$Region `
  --update-env-vars="GEMINI_LIVE_PROVIDER=gemini_api,GEMINI_LIVE_MODEL=MODELO_COMPATIBLE_VERIFICADO,GEMINI_API_KEY=VALOR_CONFIGURADO_FUERA_DEL_REPO"
```

La clave no debe figurar en manifiestos ni logs. Para
volver a Vertex AI, publica otra revisión con
`GEMINI_LIVE_PROVIDER=vertex,GEMINI_LIVE_MODEL=gemini-live-2.5-flash-native-audio`;
puedes retirar después la variable `GEMINI_API_KEY` si deja de utilizarse.

Para cambiar una credencial, actualizar la variable de entorno en una nueva revisión:

```powershell
gcloud run services update $Service `
  --region=$Region `
  --update-env-vars="TWILIO_AUTH_TOKEN=VALOR_CONFIGURADO_FUERA_DEL_REPO"
```

Cada cambio crea una revisión de Cloud Run, pero no reconstruye la imagen.
La carta documental, el prompt y los audios viven en Storage/manifiesto;
la carta estructurada de productos/precios, pedidos, horarios, mesas y ubicaciones
viven en PostgreSQL. Sus ediciones no requieren una imagen nueva ni Alembic.
Los documentos se refrescan para nuevas conversaciones; usa **Guardar y
desplegar** del administrador para una recarga de configuración mediante nueva
revisión. Solo los cambios de código requieren reconstruir la imagen, y solo
los cambios de esquema requieren el Job global de migraciones.


## 12. Pedidos y despacho periódico

Consultar [Pedidos](pedidos.md) y [alta de restaurante](alta-nuevo-cliente.md).
Las 15 variables del grupo Pedidos se configuran por servicio. El mínimo es una
variable de entorno, la carta autorizada es de BD y los documentos solo aportan
contexto. Las modalidades se entregan apagadas; una copia debe revisar sus valores
porque el origen puede tenerlas ya activadas.

El despacho usa `POST /internal/v1/notificaciones/despachar` cada minuto y bearer
`INTERNAL_DISPATCH_SECRET`. No utiliza el OAuth del Job económico ni el JWT del
personal. Scheduler se configura actualmente en `europe-west1`; consultar sus
regiones soportadas antes de usar la región de Cloud Run (`europe-southwest1`).
No imprimir la cabecera sensible ni ejecutar un despacho real como prueba local.

Activar avisos WhatsApp requiere los SID aprobados correspondientes. Se puede
activar recogida/domicilio sin ellos dejando apagados los cuatro avisos de estado;
el chatbot conserva resumen/acuse conversacional. El backend valida estas
dependencias al arrancar. Rellenar SID no enciende los avisos por sí solo.
