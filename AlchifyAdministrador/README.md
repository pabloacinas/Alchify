# Alchify Administrador

Panel interno para gestionar planes, suscripciones, pools, consumo y configuración runtime de restaurantes Alchify. La aplicación es una app independiente de Next.js; Cloud SQL y Cloud Run se administran exclusivamente desde Server Components/Server Actions.

## Desarrollo local

1. Copia `.env.example` a `.env.local`.
2. Para desarrollo rápido, define `DATABASE_URL` con una base de datos de pruebas y `ADMIN_SESSION_SECRET` con un secreto aleatorio de al menos 32 caracteres.
3. Ejecuta `npm install` y `npm run dev`.

En local la migración de `AlchifyBackend` debe estar aplicada antes de iniciar sesión. El usuario inicial es `alchify` / `alchify`; cámbialo desde **Cuenta**.

## Modelo y reglas

- `billing_plans` y `billing_plan_components` son el catálogo editable.
- `billing_subscriptions` fija fecha de alta, periodicidad (1–120 meses) y estado.
- `billing_subscription_restaurants` permite un restaurante por suscripción activa o varios dentro de un pool.
- `billing_usage_events` es histórico CRUD; cada evento debe pertenecer a un restaurante miembro.
- `admin_users` mantiene Argon2id, intentos fallidos, bloqueo de 15 minutos y versión de sesión.
- `admin_audit_log` es append-only para el rol de aplicación: cada mutación guarda antes/después. Los borrados físicos incluyen snapshots y un `batch_id` común para las cascadas.

Las etiquetas de plan son informativas: no bloquean llamadas, SMS, WhatsApp ni otros servicios. El importe mostrado es cuota fija por el ciclo más exceso sobre unidades incluidas; no se ejecutan pagos reales.

## Producción en Vercel

El proyecto Vercel recomendado es `alchify-administrador`, con región de Functions `cdg1` y dominio `admin.alchify.co`. Configura como variables de producción los valores de `.env.example` usando OIDC de Vercel y Workload Identity Federation de Google; no subas claves JSON de servicio.

Variables esenciales: `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`, `GCP_WORKLOAD_IDENTITY_POOL_ID`, `GCP_WORKLOAD_IDENTITY_POOL_PROVIDER_ID`, `GCP_SERVICE_ACCOUNT_EMAIL`, `GCP_RUN_REGION`, `INSTANCE_CONNECTION_NAME`, `IAM_DB_USER`, `DB_NAME` y `ADMIN_SESSION_SECRET`.

La sección **Configuración → Infraestructura** lee las variables declaradas directamente en los servicios de Cloud Run y permite actualizar la vista desde Google Cloud, añadir variables ausentes y sustituir el conjunto completo. Cada guardado crea una nueva revisión; WhatsApp activo exige un remitente configurado. Si el restaurante tiene un Job de reconciliación económica conocido, el panel sincroniza también su imagen y variables para que Twilio y la base de datos usen exactamente la misma configuración. La identidad WIF del administrador necesita permisos para `run.services.get`, `run.services.list`, `run.services.update`, `run.jobs.get` y `run.jobs.update`, además de `iam.serviceAccounts.actAs` sobre la cuenta de servicio del Job. La concesión limitada a la cuenta concreta se explica en [la guía operativa](docs/operacion.md); no se usa Secret Manager para este flujo.

En **Restaurantes → Documentos** se pueden consultar los recursos `context_document`, abrir PDF, editar `.txt`/`.md`, crear `.txt` y eliminar documentos. El panel usa `restaurant_resources` y el bucket que declara el servicio Cloud Run del restaurante; cada cambio queda en `admin_audit_log` y se aplica a las nuevas conversaciones del asistente. La identidad WIF del administrador necesita `roles/storage.objectUser` en cada bucket de recursos que deba administrar. Limita el permiso a esos buckets.

El despliegue de backend/migración se hace primero para que `EXPECTED_SCHEMA_REVISION` coincida con Alembic. Después despliega esta carpeta con `vercel --prod` y comprueba login, lectura de restaurantes, escritura auditada y permisos negativos.

## Operación segura

El acceso es público y se protege únicamente con la cookie de sesión y la contraseña configurada. Aunque la cookie es `HttpOnly`, `Secure` y `SameSite=Strict` (8 horas), la credencial inicial es conocida: rota la contraseña y limita el acceso de red en una capa externa si el panel se va a compartir.
