He dejado preparado Caprichos sin modificar el código runtime del backend:

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

- [Assets de Oviedo](</C:/Users/Usuario/Desktop/Alchify/Restaurantes/RestaurantesBackend/alchify-caprichos-oviedo-assets>)
- [Assets de Salinas](</C:/Users/Usuario/Desktop/Alchify/Restaurantes/RestaurantesBackend/alchify-caprichos-salinas-assets>)
- [SQL de onboarding](</C:/Users/Usuario/Desktop/Alchify/Restaurantes/RestaurantesBackend/scripts/caprichos_onboarding.sql>)
- [Generador de saludos](</C:/Users/Usuario/Desktop/Alchify/Restaurantes/RestaurantesBackend/scripts/generar_saludos_caprichos.py>)

La carpeta original mezclada ha sido eliminada. Cada sede tiene 27 voces en `audio/voices/`; `audio/greeting.wav` utiliza Kore. El SQL fue probado sobre una base temporal migrada hasta `b3c4d5e6f7a8`: crea correctamente 2/3 zonas, 10/20 mesas, 14 periodos, 6 recursos y un usuario por sede.

## 1. Variables iniciales

Ejecuta desde `Restaurantes/RestaurantesBackend`:

```powershell
cd C:\Users\Usuario\Desktop\Alchify\Restaurantes\RestaurantesBackend

$ProjectId = "alchify"
$Region = "europe-southwest1"
$ExistingService = "alchify-backend"
$RuntimeServiceAccount = "alchify-runtime@$ProjectId.iam.gserviceaccount.com"
$ConnectionName = "$ProjectId`:$Region`:alchify-database"

$OviedoService = "alchify-caprichos-oviedo"
$SalinasService = "alchify-caprichos-salinas"
$OviedoBucket = "alchify-caprichos-oviedo-assets"
$SalinasBucket = "alchify-caprichos-salinas-assets"

gcloud config set project $ProjectId

$LatestRevision = gcloud run services describe $ExistingService `
  --region=$Region `
  --format="value(status.latestReadyRevisionName)"

$RuntimeImage = gcloud run revisions describe $LatestRevision `
  --region=$Region `
  --format="value(spec.containers[0].image)"

$RuntimeImage
```

Así se reutiliza exactamente el digest desplegado actualmente.

## 2. Crear los buckets y subir los recursos

```powershell
gcloud storage buckets describe "gs://$OviedoBucket" *> $null
if ($LASTEXITCODE -ne 0) {
    gcloud storage buckets create "gs://$OviedoBucket" `
      --location=$Region `
      --uniform-bucket-level-access
}

gcloud storage buckets describe "gs://$SalinasBucket" *> $null
if ($LASTEXITCODE -ne 0) {
    gcloud storage buckets create "gs://$SalinasBucket" `
      --location=$Region `
      --uniform-bucket-level-access
}

gcloud storage rsync `
  ".\alchify-caprichos-oviedo-assets" `
  "gs://$OviedoBucket" `
  --recursive

gcloud storage rsync `
  ".\alchify-caprichos-salinas-assets" `
  "gs://$SalinasBucket" `
  --recursive
```

Da permiso de lectura a la cuenta runtime:

```powershell
gcloud storage buckets add-iam-policy-binding "gs://$OviedoBucket" `
  --member="serviceAccount:$RuntimeServiceAccount" `
  --role="roles/storage.objectViewer"

gcloud storage buckets add-iam-policy-binding "gs://$SalinasBucket" `
  --member="serviceAccount:$RuntimeServiceAccount" `
  --role="roles/storage.objectViewer"
```

Esto sigue el mecanismo oficial de IAM por bucket de [Cloud Storage](https://docs.cloud.google.com/storage/docs/access-control/using-iam-permissions).

## 3. Generar las contraseñas y ejecutar el SQL

Genera hashes Argon2 sin escribir las contraseñas en el SQL:

```powershell
$OviedoHash = & .\venv\Scripts\python.exe -c `
  "from getpass import getpass; from alchify.auth.security import hash_password; print(hash_password(getpass('Contraseña de la app para Oviedo: ')))"

$SalinasHash = & .\venv\Scripts\python.exe -c `
  "from getpass import getpass; from alchify.auth.security import hash_password; print(hash_password(getpass('Contraseña de la app para Salinas: ')))"
```

Prepara el SQL y cópialo al portapapeles:

```powershell
$Sql = Get-Content ".\scripts\caprichos_onboarding.sql" -Raw

$Sql = $Sql.Replace("__OVIEDO_PASSWORD_HASH__", $OviedoHash)
$Sql = $Sql.Replace("__SALINAS_PASSWORD_HASH__", $SalinasHash)

$Sql | Set-Clipboard
```

Ahora abre:

1. Google Cloud → Cloud SQL.
2. Instancia `alchify-database`.
3. Cloud SQL Studio.
4. Base de datos: `alchify`.
5. Usuario PostgreSQL: `alchify`.
6. Pega el contenido del portapapeles y ejecútalo.

Los usuarios de la aplicación serán:

- Oviedo: `caprichos-oviedo`
- Salinas: `caprichos-salinas`

Son usuarios de la aplicación, no usuarios PostgreSQL.

## 4. Obtener configuración común del servicio actual

Estos comandos recuperan el SID de Twilio y la clave VAPID pública del servicio existente, sin mostrar secretos:

```powershell
$ExistingJson = (gcloud run services describe $ExistingService `
  --region=$Region `
  --format=json) -join "`n"

$ExistingConfig = $ExistingJson | ConvertFrom-Json
$ExistingEnv = @{}

foreach ($Item in $ExistingConfig.spec.template.spec.containers[0].env) {
    if ($null -ne $Item.value) {
        $ExistingEnv[$Item.name] = $Item.value
    }
}

$TwilioAccountSid = $ExistingEnv["TWILIO_ACCOUNT_SID"]
$VapidPublicKey = $ExistingEnv["VAPID_PUBLIC_KEY"]

if (-not $TwilioAccountSid) {
    throw "No se pudo obtener TWILIO_ACCOUNT_SID del servicio actual"
}
```

Introduce los dos números de Twilio en formato E.164:

```powershell
$OviedoTwilioNumber = Read-Host "Número de Twilio para Oviedo, por ejemplo +34..."
$SalinasTwilioNumber = Read-Host "Número de Twilio para Salinas, por ejemplo +34..."

if ($OviedoTwilioNumber -notmatch '^\+[1-9]\d{7,14}$') {
    throw "El número de Oviedo no tiene formato E.164"
}

if ($SalinasTwilioNumber -notmatch '^\+[1-9]\d{7,14}$') {
    throw "El número de Salinas no tiene formato E.164"
}
```

## 5. Desplegar los dos servicios

Configuración común:

```powershell
$CommonEnv = @(
    "APP_ENV=production"
    "DB_USER=alchify"
    "DB_NAME=alchify"
    "INSTANCE_CONNECTION_NAME=$ConnectionName"
    "DB_POOL_SIZE=2"
    "DB_MAX_OVERFLOW=1"
    "DB_POOL_TIMEOUT=10"
    "DB_POOL_RECYCLE=1800"
    "GCP_PROJECT_ID=$ProjectId"
    "GEMINI_TEXT_LOCATION=eu"
    "GEMINI_LIVE_LOCATION=europe-southwest1"
    "GEMINI_TEXT_MODEL=gemini-3.5-flash-lite"
    "GEMINI_LIVE_MODEL=gemini-live-2.5-flash-native-audio"
    "GEMINI_LIVE_PROVIDER=vertex"
    "GEMINI_LIVE_LANGUAGE=es-ES"
    "GEMINI_LIVE_VOICE=Kore"
    "MESSAGE_CHANNEL=sms",
    "ALCHIFY_MODE=complete"
    "TWILIO_ACCOUNT_SID=$TwilioAccountSid"
    "TWILIO_VALIDATE_SIGNATURES=false"
    "SMS_ENABLED=true"
    "WHATSAPP_ENABLED=false"
    "AUTH_ACCESS_MINUTES=15"
    "AUTH_REFRESH_HOURS=12"
    "AUTH_COOKIE_SECURE=true"
    "CORS_ALLOWED_ORIGINS=https://app.alchify.co"
    "DEBUG_RESERVAS=false"
    "LOG_CALL_CONTENT=false"
    "TRANSFER_TIMEOUT_SECONDS=25"
    "VAPID_PUBLIC_KEY=$VapidPublicKey"
) -join ","

$CredentialEnv = @(
    "DB_PASSWORD=$DbPassword"
    "APP_JWT_SECRET=$AppJwtSecret"
    "INTERNAL_DISPATCH_SECRET=$InternalDispatchSecret"
    "TWILIO_AUTH_TOKEN=$TwilioAuthToken"
    "VAPID_PRIVATE_KEY=$VapidPrivateKey"
) -join ","
```

Para probar Gemini Developer API, publicar una revisión específica con
`GEMINI_LIVE_PROVIDER=gemini_api`, el modelo elegido y el secreto adicional
`GEMINI_API_KEY=$GeminiApiKey`. La clave se configura como variable de entorno,
no como secreto gestionado.

Despliega Oviedo:

```powershell
gcloud run deploy $OviedoService `
  --image=$RuntimeImage `
  --region=$Region `
  --service-account=$RuntimeServiceAccount `
  --set-cloudsql-instances=$ConnectionName `
  --set-env-vars="$CommonEnv,$CredentialEnv,RESTAURANT_ID=caprichos-oviedo,RESTAURANT_ASSETS_BUCKET=$OviedoBucket,TWILIO_SMS_FROM_NUMBER=$OviedoTwilioNumber,TWILIO_TRANSFER_PHONE_NUMBER=+34984183686" `
  --port=8080 `
  --cpu=1 `
  --memory=1Gi `
  --concurrency=4 `
  --min-instances=0 `
  --max-instances=1 `
  --timeout=3600 `
  --cpu-boost `
  --allow-unauthenticated
```

Despliega Salinas:

```powershell
gcloud run deploy $SalinasService `
  --image=$RuntimeImage `
  --region=$Region `
  --service-account=$RuntimeServiceAccount `
  --set-cloudsql-instances=$ConnectionName `
  --set-env-vars="$CommonEnv,$CredentialEnv,RESTAURANT_ID=caprichos-salinas,RESTAURANT_ASSETS_BUCKET=$SalinasBucket,TWILIO_SMS_FROM_NUMBER=$SalinasTwilioNumber,TWILIO_TRANSFER_PHONE_NUMBER=+34985926153" `
  --port=8080 `
  --cpu=1 `
  --memory=1Gi `
  --concurrency=4 `
  --min-instances=0 `
  --max-instances=1 `
  --timeout=3600 `
  --cpu-boost `
  --allow-unauthenticated
```

Cloud Run admite directamente estas configuraciones mediante `--set-env-vars`, `--service-account` y `--set-cloudsql-instances`. [Referencia de despliegue](https://docs.cloud.google.com/sdk/gcloud/reference/run/deploy).

## 6. Configurar el host público propio

Obtén las URLs:

```powershell
$OviedoUrl = gcloud run services describe $OviedoService `
  --region=$Region `
  --format="value(status.url)"

$SalinasUrl = gcloud run services describe $SalinasService `
  --region=$Region `
  --format="value(status.url)"

$OviedoHost = ([uri]$OviedoUrl).Host
$SalinasHost = ([uri]$SalinasUrl).Host

Write-Host "Oviedo:  $OviedoUrl"
Write-Host "Salinas: $SalinasUrl"
```

Actualiza cada servicio:

```powershell
gcloud run services update $OviedoService `
  --region=$Region `
  --update-env-vars="TELEFONIA_PUBLIC_HOST=$OviedoHost"

gcloud run services update $SalinasService `
  --region=$Region `
  --update-env-vars="TELEFONIA_PUBLIC_HOST=$SalinasHost"
```

## 7. Configurar Twilio

En el número de Oviedo:

```text
Voice webhook:
https://HOST-DE-OVIEDO/voice
Método: POST
```

En el número de Salinas:

```text
Voice webhook:
https://HOST-DE-SALINAS/voice
Método: POST
```

Cada número debe apuntar exclusivamente a su servicio.

## 8. Comprobación

```powershell
Invoke-RestMethod "$OviedoUrl/health/live"
Invoke-RestMethod "$OviedoUrl/health/ready"

Invoke-RestMethod "$SalinasUrl/health/live"
Invoke-RestMethod "$SalinasUrl/health/ready"
```

Finalmente, la aplicación de Oviedo debe usar `$OviedoUrl` como backend y la de Salinas `$SalinasUrl`. El nombre de usuario por sí solo no selecciona el restaurante: la separación la determina la URL del servicio.

Las variables realmente distintas son `RESTAURANT_ID`, `RESTAURANT_ASSETS_BUCKET`, `TELEFONIA_PUBLIC_HOST`, `TWILIO_SMS_FROM_NUMBER` y `TWILIO_TRANSFER_PHONE_NUMBER`. La voz debe permanecer en `Kore` mientras `greeting.wav` sea el saludo generado con Kore.
