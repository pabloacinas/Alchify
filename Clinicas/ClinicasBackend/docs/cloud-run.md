# Preparación y publicación de clínicas

Este procedimiento está preparado, pero no ejecutado. No modifica el workflow ni los recursos de restaurantes. Usa proyecto `alchify`, Cloud Run/SQL/Storage en `europe-southwest1`, Scheduler en `europe-west1`, y las cuentas de proveedores existentes. La base lógica es `alchify_clinics`, con usuario propio; la instancia SQL sigue siendo `alchify-database`.

## Archivos privados y cuentas

`production.env.example` enumera la configuración de runtime. Prepara fuera del control de versiones un JSON plano `clinic.production.private.json` con las mismas claves y valores de cadena. No incluyas `INITIAL_APP_*`, `DATABASE_URL` ni rutas locales. Define:

- `APP_ENV=production`, `CLINIC_ID=clinica-demo`, `DB_NAME=alchify_clinics`, `DB_USER=alchify_clinics_runtime`, contraseña propia e `INSTANCE_CONNECTION_NAME=alchify:europe-southwest1:alchify-database`.
- `CLINIC_ASSETS_BUCKET` exclusivo con prefijo obligatorio `alchify-clinics-` (por ejemplo `alchify-clinics-clinica-demo-assets`); identidad/nombre/contexto propios en el bootstrap y PostgreSQL.
- Modelos, voz y controles del perfil de referencia; `AUTH_COOKIE_SECURE=true` y `TWILIO_VALIDATE_SIGNATURES=true`.
- Secretos JWT/interno/VAPID propios. Twilio/Gemini pueden usar las cuentas existentes; números, destinos de transferencia y plantillas deben pertenecer a clínicas.
- `TELEFONIA_PUBLIC_HOST` del servicio; `BILLING_ADMIN_URL` y `BILLING_BRIDGE_SECRET` vacíos.

Crea un segundo JSON privado para el job de bootstrap con esos mismos valores y además las dos claves de `bootstrap.env.example`. El servicio no necesita conservar las credenciales iniciales.

La identidad runtime existente necesita Cloud SQL Client, Vertex AI y acceso al bucket propio. La identidad que aprovisiona necesita crear bases/usuarios, gestionar Cloud Run/Jobs, Storage/Scheduler e impersonar la cuenta runtime. El script concede al runtime `roles/run.invoker` solo sobre los nuevos jobs para su invocación por Scheduler. No modifica permisos de restaurantes.

## Primera instalación (solo cuando se solicite)

Desde la raíz del repositorio construye y publica únicamente imágenes de clínicas, con una etiqueta explícita:

```powershell
$Registry='europe-southwest1-docker.pkg.dev/alchify/alchify'
$Tag='ETIQUETA_REVISADA'
gcloud auth configure-docker europe-southwest1-docker.pkg.dev
docker build -f Clinicas/ClinicasBackend/Dockerfile -t "$Registry/alchify-clinics-backend:$Tag" Clinicas/ClinicasBackend
docker build -f Clinicas/ClinicasBackend/Dockerfile.migrate -t "$Registry/alchify-clinics-migrate:$Tag" Clinicas/ClinicasBackend
docker push "$Registry/alchify-clinics-backend:$Tag"
docker push "$Registry/alchify-clinics-migrate:$Tag"
```

El script `scripts/provision_cloud.ps1` valida parámetros por defecto y solo actúa con `-Apply`. Acepta `-EnvironmentJson`, `-BootstrapEnvironmentJson`, ambas imágenes y un servicio `alchify-clinic-*`. Rechaza bases/usuarios de restaurantes y variables `RESTAURANT_*`.

1. Ejecuta primero con `-Apply -InfrastructureOnly`: crea únicamente base/usuario/bucket y copia recursos de ejemplo sin sobrescribir objetos existentes.
2. Como propietario de Cloud SQL, conectado **exclusivamente a `alchify_clinics`**, aplica `scripts/prepare_database.sql`. Es asignación administrativa de propiedad/permisos; las tablas las creará Alembic.
3. Repite con `-Apply` sin `-InfrastructureOnly`: prepara y ejecuta el job Alembic, ejecuta el bootstrap administrativo separado y despliega el servicio.
4. Comprueba que la revisión creada coincide con la preparada y que `/health/live` y `/health/ready` responden. Configura los webhooks de los números propios y verifica una llamada/WhatsApp antes de considerarlo operativo.
5. Sustituye el contexto ficticio, nombre, horarios y teléfono de recepción antes de usar pacientes reales. El script no copia datos ni contratos de restaurantes.

La plantilla conserva 1 CPU, 512 MiB, concurrencia 80, timeout 300 s, escalado 0–20, CPU throttling/boost, puerto 8080 y startup HTTP `/health/ready`. La suma de conexiones de nuevas instancias comparte capacidad SQL con restaurantes; comprobarla antes de abrir tráfico.

Se crean jobs `alchify-clinics-economics-<sufijo>` y `alchify-clinics-notifications-<sufijo>`, con la misma imagen/entorno y conexión SQL del servicio. Los Scheduler se ejecutan respectivamente a las 04:00 y cada minuto, en `Europe/Madrid`, con OAuth hacia la API Run Jobs. La cola también intenta enviar después del commit de una cita; el job recupera pendientes y reintentos. No hay recordatorios de pacientes programados.

## Publicaciones posteriores

El workflow `.github/workflows/deploy-clinics.yml` es exclusivamente manual. Selecciona un servicio ya aprovisionado `alchify-clinic-*`. Usa las variables GitHub/WIF existentes y el entorno protegido `production`.

Ejecuta pruebas con PostgreSQL desechable, valida pertenencia y base del servicio/job, construye imágenes separadas con SHA, migra antes del servicio, conserva el entorno explícito, comprueba revisión/imagen/salud y sincroniza jobs económicos y de avisos. No se publica automáticamente por push ni cambia destinos de restaurantes. Las referencias Secret Manager no se convierten a texto: el exportador las rechaza y exige preparar una ruta que preserve sus referencias.

## Rollback y límites

Registrar imagen/revisión anteriores antes de publicar y mantener backups/PITR de la base. Ante fallo de migración no publicar el servicio. Tras un fallo del servicio, devolver el tráfico a su revisión anterior si el esquema sigue siendo compatible. La migración inicial no tiene downgrade destructivo; no se ejecuta Alembic desde Uvicorn.

Los canales operan aunque no exista un plan comercial. `configure_plan.py` crea acuerdos locales y admite `subscription_id` para añadir otra clínica a un pool compatible. Las tarifas de proveedor heredadas están fechadas y pueden actualizarse con `configure_pricing.py`; no se presentan como una consulta actual de precios. Los cobros Stripe, la app y el administrador de clínicas quedan pendientes de su proyecto correspondiente.
