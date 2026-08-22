# Despliegue en Cloud Run y Cloud SQL

Esta guía no ejecuta ni crea recursos automáticamente. Los comandos son una
plantilla para PowerShell y deben completarse con los identificadores reales.

## Arquitectura

- Cloud Run Service: FastAPI, Twilio Voice/Media Streams y API administrativa.
- Cloud Run Job: Alembic y seed, ejecutado antes de publicar una imagen nueva.
- Cloud SQL PostgreSQL 16: persistencia operativa.
- Secret Manager: contraseñas, tokens y claves privadas.
- Cuenta de servicio: ADC para Vertex AI, sin archivos JSON en Cloud Run.

El modelo de texto predeterminado es `gemini-3.5-flash-lite`. El modelo Live se
mantiene en `gemini-live-2.5-flash-native-audio`.

## 1. Variables de trabajo

```powershell
$ProjectId = "alchify"
$Region = "europe-southwest1"
$Repository = "alchify"
$Service = "alchify-backend"
$MigrationJob = "alchify-migrate"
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

Crear desde Cloud SQL en la consola con una configuración orientada a minimizar
el coste durante desarrollo y primeras pruebas:

1. PostgreSQL 16 en `europe-southwest1`.
2. Elegir la edición **Enterprise**, no Enterprise Plus.
3. Elegir el tipo de máquina compartida **`db-f1-micro`**.
4. Usar disponibilidad **Single zone / zonal**, sin alta disponibilidad (HA).
5. Elegir el almacenamiento SSD mínimo disponible y no sobredimensionarlo.
6. Crear la base `alchify` y el usuario `alchify`.
7. Activar backups automáticos.
8. Dejar **Point-in-Time Recovery (PITR) desactivado por ahora**.
9. Activar protección contra eliminación.
10. No crear réplicas.
11. No añadir redes autorizadas si se usa la integración de Cloud Run.

Esta configuración está pensada para una fase sin clientes reales. Cuando haya
datos reales de clientes conviene volver a valorar PITR, el tamaño de la
instancia y, más adelante, HA.

Obtener el connection name:

```powershell
$ConnectionName = gcloud sql instances describe $SqlInstance `
  --format="value(connectionName)"
```

Opcionalmente, en Cloud SQL Studio:

```sql
ALTER DATABASE alchify SET timezone TO 'Europe/Madrid';
```

La aplicación construye la conexión por el socket
`/cloudsql/PROJECT:REGION:INSTANCE` a partir de:

- `DB_USER`
- `DB_PASSWORD`
- `DB_NAME`
- `INSTANCE_CONNECTION_NAME`

`DATABASE_URL` sigue teniendo prioridad para desarrollo local y compatibilidad.

## 5. Secret Manager

Crear desde la consola para no dejar valores en el historial de PowerShell:

- `alchify-db-password`
- `alchify-app-jwt-secret`
- `alchify-internal-dispatch-secret`
- `alchify-twilio-auth-token`
- `alchify-initial-app-password`
- `alchify-transfer-phone-number`, si se activa la transferencia
- `alchify-vapid-private-key`, si se activa Web Push
- `alchify-expo-access-token`, si Expo exige token

Las referencias de variables de entorno deben fijar una versión numérica. Para
rotar un secreto: crear una versión, desplegar una revisión referenciándola,
verificar y después deshabilitar la versión anterior.

## 6. Variables normales del servicio

Configuración base recomendada para esta fase de coste mínimo:

```text
APP_ENV=production
DB_USER=alchify
DB_NAME=alchify
INSTANCE_CONNECTION_NAME=PROJECT:REGION:INSTANCE
RESTAURANT_TIMEZONE=Europe/Madrid
DB_POOL_SIZE=2
DB_MAX_OVERFLOW=1
DB_POOL_TIMEOUT=10
DB_POOL_RECYCLE=1800

GCP_PROJECT_ID=PROJECT_ID
GEMINI_TEXT_LOCATION=eu
GEMINI_LIVE_LOCATION=europe-southwest1
GEMINI_TEXT_MODEL=gemini-3.5-flash-lite
GEMINI_LIVE_MODEL=gemini-live-2.5-flash-native-audio
GEMINI_LIVE_LANGUAGE=es-ES
GEMINI_LIVE_VOICE=Umbriel

MESSAGE_CHANNEL=whatsapp
TWILIO_ACCOUNT_SID=AC...
TWILIO_SMS_FROM_NUMBER=+...
TWILIO_WHATSAPP_FROM_NUMBER=+...
TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE=HX...
TWILIO_VALIDATE_SIGNATURES=true
SMS_ENABLED=false
WHATSAPP_ENABLED=true
SMS_DEFAULT_COUNTRY_CODE=+34
WHATSAPP_DEFAULT_COUNTRY_CODE=+34

RESTAURANT_NAME=Alchi Burger
ASSISTANT_NAME=Alchi
RESTAURANT_CONTACT_EMAIL=alchify.ai@gmail.com
RESERVATION_DURATION_HOURS=1
MAX_PARTY_SIZE=40

AUTH_ACCESS_MINUTES=15
AUTH_REFRESH_HOURS=12
AUTH_COOKIE_SECURE=true
CORS_ALLOWED_ORIGINS=https://app.alchify.co
VAPID_PUBLIC_KEY=
VAPID_SUBJECT=mailto:alchify.ai@gmail.com
DEBUG_RESERVAS=false
LOG_CALL_CONTENT=false
TRANSFER_TIMEOUT_SECONDS=25
```

No configurar `GOOGLE_APPLICATION_CREDENTIALS`: el SDK usa la cuenta de
servicio del runtime. Cloud Run proporciona `PORT` automáticamente.

El pool de base de datos se mantiene deliberadamente pequeño mientras Cloud Run
está limitado a una sola instancia. Con `DB_POOL_SIZE=2` y
`DB_MAX_OVERFLOW=1`, el servicio puede abrir hasta 3 conexiones simultáneas a
Cloud SQL, además de conexiones puntuales de migración o administración.

## 7. Imágenes

Desde `AlchifyBackend`:

```powershell
docker build -f Dockerfile -t "${Registry}/alchify-backend:$Tag" .
docker build -f Dockerfile.migrate -t "${Registry}/alchify-migrate:$Tag" .
docker push "${Registry}/alchify-backend:$Tag"
docker push "${Registry}/alchify-migrate:$Tag"
```

Para reducir almacenamiento innecesario en Artifact Registry, evitar acumular
indefinidamente imágenes antiguas. Más adelante se puede configurar una cleanup
policy que conserve únicamente las versiones recientes necesarias.

## 8. Job de migración

`Dockerfile.migrate` ya ejecuta `alembic upgrade head` y el seed por defecto.

```powershell
gcloud run jobs deploy $MigrationJob `
  --image="${Registry}/alchify-migrate:$Tag" `
  --region=$Region `
  --service-account=$MigrationSa `
  --set-cloudsql-instances=$ConnectionName `
  --set-env-vars="DB_NAME=alchify,DB_USER=alchify,INSTANCE_CONNECTION_NAME=$ConnectionName,INITIAL_APP_USERNAME=alchiburger" `
  --set-secrets="DB_PASSWORD=alchify-db-password:VERSION,INITIAL_APP_PASSWORD=alchify-initial-app-password:VERSION" `
  --tasks=1 `
  --parallelism=1 `
  --max-retries=0 `
  --task-timeout=10m

gcloud run jobs execute $MigrationJob --region=$Region --wait
```

No desplegar la revisión web si el Job falla.

El Job solo consume recursos cuando se ejecuta, por lo que no es necesario
mantener infraestructura dedicada para las migraciones.

## 9. Servicio Cloud Run

Primero se puede desplegar la imagen y completar variables/secretos desde
`Cloud Run > Edit and deploy new revision > Containers > Variables and secrets`.

Para esta fase, mantener `min-instances=0` para que Cloud Run pueda escalar a
cero cuando no haya tráfico, y limitar `max-instances=1` para evitar crear
instancias innecesarias y limitar también las conexiones máximas a Cloud SQL.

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
  --max-instances=1 `
  --timeout=3600 `
  --no-use-http2
```

Mantener 1 CPU y 1 GiB de RAM aunque todavía no haya clientes. El servicio
mantiene FastAPI, Twilio Media Streams, sesiones Gemini Live y WebSockets
largos; reducir memoria aporta poco ahorro mientras `min-instances=0` y puede
aumentar el riesgo de errores por falta de memoria.

Referencias de secretos del servicio:

```text
DB_PASSWORD=alchify-db-password:VERSION
APP_JWT_SECRET=alchify-app-jwt-secret:VERSION
INTERNAL_DISPATCH_SECRET=alchify-internal-dispatch-secret:VERSION
TWILIO_AUTH_TOKEN=alchify-twilio-auth-token:VERSION
TWILIO_TRANSFER_PHONE_NUMBER=alchify-transfer-phone-number:VERSION
VAPID_PRIVATE_KEY=alchify-vapid-private-key:VERSION
EXPO_ACCESS_TOKEN=alchify-expo-access-token:VERSION
```

Omitir los secretos de funciones no utilizadas. La validación de producción
impide arrancar con JWT/dispatcher locales, cookies inseguras, firmas Twilio
desactivadas o credenciales obligatorias ausentes.

Configurar checks desde la consola:

- startup HTTP: `/health/ready`, timeout 3 s, periodo 5 s;
- liveness HTTP: `/health/live`;
- readiness HTTP: `/health/ready`, si la función está disponible en la región.

Una instancia puede abrir hasta `DB_POOL_SIZE + DB_MAX_OVERFLOW` conexiones. Con
los valores recomendados para esta fase y una sola instancia, el máximo teórico
del servicio es 3, más migraciones y administración.

Cuando haya tráfico real se puede aumentar `--max-instances` sin cambiar la
arquitectura. Al hacerlo, revisar también el tamaño del pool y la capacidad de
Cloud SQL.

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

Actualizar el frontend:

```text
EXPO_PUBLIC_API_URL=https://URL-DEL-SERVICIO
```

La URL debe aparecer exactamente en `CORS_ALLOWED_ORIGINS` y producción debe
usar `AUTH_COOKIE_SECURE=true`.

El domain mapping directo de Cloud Run no está disponible en todas las regiones.
Para `api.alchify.co` desde Madrid se puede usar inicialmente `run.app` o añadir
después un balanceador HTTPS externo con serverless NEG y certificado gestionado.

Mientras no haya clientes reales, usar directamente la URL `run.app` evita
añadir infraestructura que no aporta valor en esta fase.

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

Para cambiar un secreto, crear una nueva versión y actualizar la referencia:

```powershell
gcloud run services update $Service `
  --region=$Region `
  --update-secrets="TWILIO_AUTH_TOKEN=alchify-twilio-auth-token:NUEVA_VERSION"
```

Cada cambio crea una revisión de Cloud Run, pero no reconstruye la imagen.
Carta, horario, audios, mesas, ubicaciones y código sí requieren una imagen
nueva; los cambios de mesas/ubicaciones requieren además ejecutar el Job.

## 12. Evolución cuando haya clientes reales

La configuración anterior prioriza el coste mínimo durante desarrollo y pruebas.
No es necesario rehacer la arquitectura cuando Alchify empiece a tener clientes.

Revisar progresivamente:

1. Activar Point-in-Time Recovery cuando existan reservas y datos de clientes
   que no sea aceptable perder entre backups.
2. Subir Cloud SQL desde `db-f1-micro` cuando CPU, memoria, conexiones o latencia
   indiquen que la instancia se queda pequeña.
3. Aumentar `--max-instances` de Cloud Run cuando una única instancia deje de ser
   suficiente.
4. Revisar `DB_POOL_SIZE` y `DB_MAX_OVERFLOW` al aumentar el número máximo de
   instancias.
5. Valorar HA cuando una interrupción zonal tenga impacto comercial suficiente
   para justificar el coste adicional.
6. Mantener backups y protección contra eliminación desde el principio.
7. Valorar un dominio propio para la API y balanceador externo únicamente cuando
   aporte una necesidad real de producto u operación.
