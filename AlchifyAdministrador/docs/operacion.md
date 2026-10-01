# Guía operativa

## Primera puesta en marcha

1. Aplicar la migración de backend y comprobar que `alembic_version` coincide con `alembic heads` y con `Config.EXPECTED_SCHEMA_REVISION` en `AlchifyBackend/alchify/config.py`. No copies una revisión histórica de esta guía.
2. Crear/usar la cuenta `alchify-admin-vercel@alchify.iam.gserviceaccount.com` y el proveedor WIF `vercel/alchify-administrador`.
3. En Vercel, añadir a producción las variables de `.env.example`. `GCP_AUDIENCE` debe ser `https://oidc.vercel.com/alchify`; `INSTANCE_CONNECTION_NAME` es `alchify:europe-southwest1:alchify-database`.
4. Generar `ADMIN_SESSION_SECRET` con un generador criptográfico y guardarlo como variable sensible. Nunca lo subas a Git.
5. Añadir `admin.alchify.co` al proyecto `alchify-administrador` y verificar el CNAME que indique Vercel.
6. Conceder a `alchify-admin-vercel@alchify.iam.gserviceaccount.com` permisos para leer/listar/actualizar servicios y Jobs de Cloud Run. La opción simple es `roles/run.admin`; con rol personalizado hacen falta `run.services.get`, `run.services.list`, `run.services.update`, `run.jobs.get` y `run.jobs.update`. Para actualizar un Job también necesita `iam.serviceAccounts.actAs` sobre la cuenta de servicio que ejecuta ese Job. Conceder `roles/iam.serviceAccountUser` en esa cuenta concreta, no en todo el proyecto. El Job `alchify-economics-reconcile` usa actualmente `alchify-migrate@alchify.iam.gserviceaccount.com`:

   ```powershell
   gcloud iam service-accounts add-iam-policy-binding alchify-migrate@alchify.iam.gserviceaccount.com `
     --project=alchify `
     --member="serviceAccount:alchify-admin-vercel@alchify.iam.gserviceaccount.com" `
     --role="roles/iam.serviceAccountUser"
   ```

   Para otros Jobs, consultar primero su cuenta con `gcloud run jobs describe NOMBRE --project=alchify --region=europe-southwest1 --format="value(spec.template.spec.template.spec.serviceAccountName)"` y conceder el permiso únicamente sobre esa cuenta si hace falta.
7. Conceder a la misma identidad `roles/storage.objectUser` solo en los buckets de recursos de los restaurantes que administrará. El panel obtiene cada nombre de bucket de `RESTAURANT_ASSETS_BUCKET` en el servicio Cloud Run correspondiente.

Con CLI autenticada, el flujo mínimo es:

```powershell
vercel link --yes --project alchify-administrador --scope alchify
vercel env add ADMIN_SESSION_SECRET production
vercel env add GCP_PROJECT_NUMBER production
vercel env add GCP_AUDIENCE production
vercel --prod --yes
vercel domains add admin.alchify.co alchify-administrador
```

## Gestión diaria

- **Resumen** muestra restaurantes, plan activo, cuota mensual y eventos.
- **Planes** edita componentes y ofrece duplicar antes de tocar un plan reutilizado.
- **Suscripciones y pools** asigna uno o varios restaurantes; al guardar se mueve la membresía para mantener la unicidad.
- **Consumo** permite crear, editar y borrar eventos históricos; cada operación recalcula la estimación informativa.
- **Auditoría** conserva antes/después y `batch_id` para cascadas.
- **Cuenta** permite rotar la contraseña; al cambiarla se invalidan las sesiones anteriores.
- **Configuración → Infraestructura** carga las variables declaradas en cada servicio Cloud Run. **Actualizar desde Google Cloud** vuelve a consultar el servicio seleccionado y descarta los cambios locales tras confirmación. Una variable ausente en Cloud Run no aparece en la lista; si falta `TWILIO_WHATSAPP_FROM_NUMBER` en Alchi Burger, el panel ofrece añadirla. Guardar sustituye el conjunto de variables del contenedor principal, espera la nueva revisión y sincroniza sus variables e imagen con el Job económico correspondiente. El panel rechaza WhatsApp activo sin remitente para evitar que el backend deje de estar preparado. Si el Job todavía no existe, muestra una advertencia sin revertir el servicio.
- **Restaurantes → Documentos** muestra los archivos de contexto de cada restaurante. Permite abrir PDF, editar texto, crear `.txt` y eliminar documentos con comprobación de versión y auditoría. Los cambios llegan a conversaciones nuevas sin reiniciar el backend.

El importe mostrado es cuota fija por los meses del ciclo más exceso sobre las unidades incluidas. No se cobran pagos reales ni se bloquean servicios.

## Cambios manuales SQL

Voz (`GEMINI_LIVE_VOICE`), saludo (`SALUDO_GRABACION`) y transferencia se
gestionan exclusivamente en Configuración → Infraestructura. Ya no se aplican
los overrides históricos `assistant_*` de PostgreSQL ni se editan desde la
aplicación de personal. Para activar transferencia, `CALL_TRANSFER_ENABLED=true`
requiere un destino internacional completo en `TWILIO_TRANSFER_PHONE_NUMBER`.
`TRANSFER_CALLER_ID` identifica al llamante ante el destinatario; vacío hereda
el remitente del servicio y, si se indica, Twilio debe autorizarlo.

El guardado rechaza destino ausente, teléfonos incompletos y bucles al número
de entrada. La auditoría del entorno conserva un snapshot técnico de voz,
modelo, región, saludo, temporizadores y transferencia antes/después, con
teléfonos enmascarados y sin credenciales. Las revisiones de Cloud Run siguen
permitiendo consultar los valores completos a operadores autorizados.

Los planes se pueden modificar desde el panel o con SQL ejecutado por un operador con permisos de migración. Un cambio típico conserva los códigos únicos:

```sql
UPDATE billing_plans
SET name = 'Plan actualizado', updated_at = now()
WHERE id = 'plan-id';

UPDATE billing_plan_components
SET included_units = 1000, overage_unit_price = 0.03
WHERE plan_id = 'plan-id' AND code = 'whatsapp';
```

No borres filas de `admin_audit_log`. Para un borrado físico usa la zona de peligro del panel, que guarda snapshots y elimina en una única transacción.

## Incidencias y rollback

- Si el readiness del backend falla por revisión, despliega una imagen con `EXPECTED_SCHEMA_REVISION` igual a Alembic; no edites la tabla de versión a mano.
- Si una migración falla, consulta la ejecución del job `alchify-migrate` y sus logs antes de reintentar.
- Revocar el acceso del panel consiste en quitar `roles/iam.workloadIdentityUser` al principal WIF o desactivar `admin_users.active`; no es necesario tocar reservas ni otras tablas operativas.
- La contraseña inicial es `alchify/alchify` y es pública por decisión del proyecto: rótala antes de dar acceso a la URL.
