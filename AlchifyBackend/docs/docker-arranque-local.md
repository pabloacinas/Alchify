# Arranque local con Docker después de reiniciar

Este procedimiento levanta PostgreSQL, aplica las migraciones y arranca el
backend. Los datos locales se conservan entre reinicios porque PostgreSQL usa
el volumen `postgres_data`.

## 1. Abrir Docker Desktop

Inicia Docker Desktop y espera a que indique que el motor está en ejecución.
Después abre PowerShell y sitúate en el directorio del backend:

```powershell
cd C:\Users\Usuario\Desktop\AsistenteIA\Restaurantes\AlchiBurger\AlchifyBackend
docker info
```

Si `docker info` devuelve datos del servidor, Docker está listo. Si falla,
espera a que Docker Desktop termine de arrancar.

## 2. Arrancar el servicio

```powershell
docker compose up -d
docker compose ps
```

Compose realiza esta secuencia automáticamente:

1. Arranca `postgres`.
2. Ejecuta `migrate` para aplicar Alembic y sincronizar la configuración de
   ubicaciones y mesas.
3. Arranca `backend` solo si `migrate` termina correctamente.

Es normal que `migrate` aparezca como `exited (0)`: es una tarea de un solo
uso, no un servicio que deba permanecer activo.

El backend queda disponible en `http://localhost:8080`.

La migración crea idempotentemente la cuenta operativa local:

- usuario: `alchiburger`
- contraseña: `alchiburger`

La contraseña sólo se almacena como hash Argon2. Esta credencial conocida es
adecuada únicamente para desarrollo; en un despliegue real cámbiala desde la
aplicación y configura un `APP_JWT_SECRET` aleatorio.

## 3. Comprobar que está listo

```powershell
Invoke-WebRequest http://localhost:8080/health/live
Invoke-WebRequest http://localhost:8080/health/ready
```

Ambas peticiones deben devolver el estado `200`. La comprobación `ready`
también valida la conexión con PostgreSQL y que la revisión Alembic aplicada
sea la esperada.

Si no arranca o quieres ver el motivo:

```powershell
docker compose logs --tail=100 migrate
docker compose logs --tail=100 backend
docker compose logs --tail=100 postgres
```

Para seguir los logs en tiempo real, usa por ejemplo:

```powershell
docker compose logs -f backend
```

Pulsa `Ctrl+C` para dejar de ver los logs; el servicio seguirá ejecutándose.

## Detener y volver a arrancar

Para detener los contenedores conservando la base de datos:

```powershell
docker compose down
```

Para volver a iniciarlos:

```powershell
docker compose up -d
```

No uses `docker compose down -v` salvo que quieras eliminar deliberadamente
todos los datos locales de PostgreSQL y empezar desde una instalación limpia.

## Cuando cambie el código o la imagen

Después de cambios en el backend, recompila y reinicia los servicios:

```powershell
docker compose up -d --build
```

Después de incorporar una migración Alembic nueva, el mismo comando ejecuta
de nuevo `migrate` antes de levantar el backend.

## Credenciales para llamadas reales

El repositorio incluye un `compose.override.yaml` local (ignorado por Git) que
monta el archivo ADC de Google Cloud en modo solo lectura. También mantiene el
montaje de `private_secrets.py` como compatibilidad temporal, aunque la opción
recomendada es trasladar esos valores a `.env` usando los nombres documentados
en `.env.example`.

Como mínimo, para llamadas reales configura `GCP_PROJECT_ID`, las variables
`TWILIO_*` y `MESSAGE_CHANNEL`. Las variables de entorno siempre tienen
prioridad sobre el archivo Python local.

Configura en `.env` la ruta del ADC del host:

```dotenv
GOOGLE_APPLICATION_CREDENTIALS_HOST=C:/Users/Usuario/AppData/Roaming/gcloud/application_default_credentials.json
```

Si todavía no existe el archivo ADC, créalo con:

```powershell
gcloud auth application-default login
```

Después recrea el backend para aplicar los montajes:

```powershell
docker compose up -d --force-recreate backend
docker compose exec backend sh -c "test -r /run/secrets/google-adc.json && echo adc-mounted"
```

El estado saludable del backend no comprueba que Gemini haya podido iniciar;
la prueba explícita es:

```powershell
docker compose exec backend python -c "from alchify.llm.client import obtener_cliente; obtener_cliente(); print('gemini-client-ok')"
```

No copies ninguno de estos archivos a la imagen ni los subas al repositorio.

## Aplicación web y CORS

Con el backend saludable, sigue el arranque del cliente en
[`AlchifyAplicacion/README.md`](../../AlchifyAplicacion/README.md). El origen
local permitido por defecto es `http://localhost:8081`. Si usas otro puerto,
añádelo explícitamente en `CORS_ALLOWED_ORIGINS`; no se admiten comodines con
cookies de sesión.

## Push local

El centro de notificaciones funciona sin claves push. Para recibir Web Push,
genera VAPID y copia los dos valores que imprime el siguiente comando a `.env`:

```powershell
docker compose run --rm backend python scripts/generate_vapid_keys.py
```

```dotenv
VAPID_PUBLIC_KEY=...
VAPID_PRIVATE_KEY=...
VAPID_SUBJECT=mailto:admin@alchify.co
```

Después ejecuta `docker compose up -d --force-recreate backend`. El permiso se
solicita únicamente al pulsar **Activar push** en la aplicación. En producción
Web Push requiere HTTPS; `localhost` se considera un contexto seguro durante
el desarrollo.

La cola también se puede procesar manualmente:

```powershell
$headers = @{ Authorization = "Bearer $env:INTERNAL_DISPATCH_SECRET" }
Invoke-RestMethod -Method Post -Headers $headers http://localhost:8080/internal/v1/notificaciones/despachar
```
