# Guía operativa

## Primera puesta en marcha

1. Aplicar la migración de backend y comprobar que `alembic_version` coincide con `alembic heads` y con `Config.EXPECTED_SCHEMA_REVISION` en `Restaurantes/RestaurantesBackend/alchify/config.py`. No copies una revisión histórica de esta guía.
2. Crear/usar la cuenta `alchify-admin-vercel@alchify.iam.gserviceaccount.com` y el proveedor WIF `vercel/alchify-administrador`.
3. En Vercel, añadir a producción las variables de `.env.example`. `GCP_AUDIENCE` debe ser `https://oidc.vercel.com/alchify`; `INSTANCE_CONNECTION_NAME` es `alchify:europe-southwest1:alchify-database`.
4. Generar `ADMIN_SESSION_SECRET` con un generador criptográfico y guardarlo como variable sensible. Nunca lo subas a Git.
5. Añadir `admin.alchify.co` al proyecto `alchify-administrador` y verificar el CNAME que indique Vercel.
6. Conceder a `alchify-admin-vercel@alchify.iam.gserviceaccount.com` permisos para leer/listar/actualizar servicios y Jobs de Cloud Run. La opción simple es `roles/run.admin`; con rol personalizado hacen falta `run.services.get`, `run.services.list`, `run.services.update`, `run.jobs.get` y `run.jobs.update`. Para actualizar un Job también necesita `iam.serviceAccounts.actAs` sobre la cuenta de servicio que ejecuta ese Job. Conceder `roles/iam.serviceAccountUser` en esa cuenta concreta, no en todo el proyecto. El Job `alchify-economics-reconcile-alchiburger` usa actualmente `alchify-migrate@alchify.iam.gserviceaccount.com`:

   ```powershell
   gcloud iam service-accounts add-iam-policy-binding alchify-migrate@alchify.iam.gserviceaccount.com `
     --project=alchify `
     --member="serviceAccount:alchify-admin-vercel@alchify.iam.gserviceaccount.com" `
     --role="roles/iam.serviceAccountUser"
   ```

   Para otros Jobs, consultar primero su cuenta con `gcloud run jobs describe NOMBRE --project=alchify --region=europe-southwest1 --format="value(spec.template.spec.template.spec.serviceAccountName)"` y conceder el permiso únicamente sobre esa cuenta si hace falta.
7. Conceder a la misma identidad `roles/storage.objectUser` solo en los buckets de recursos de los restaurantes que administrará. El panel obtiene cada nombre de bucket de `RESTAURANT_ASSETS_BUCKET` en el servicio Cloud Run correspondiente.
8. El usuario PostgreSQL `IAM_DB_USER` necesita `SELECT, DELETE` sobre
   `public.reservas_mesas` para eliminar mesas y sus asignaciones. Aplicar
   `Restaurantes/RestaurantesBackend/scripts/grant_admin_table_deletion.sql` con `psql`, como
   propietario de la tabla, pasando `-v admin_role='alchify-admin-vercel@alchify.iam'`.
   El script verifica ambos permisos; no concede escritura sobre reservas ni
   cambia datos. Un permiso SQL se aplica de inmediato, sin redesplegar Vercel.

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

Con saludo generado, la ausencia del WAV de saludo no bloquea el guardado de
horarios ni de otros ajustes, aunque el recurso antiguo figure como obligatorio.
El modo grabado sigue exigiendo su audio, y cualquier WAV que se suba se valida
antes de guardar. El guardado mantiene la transacción y la auditoría habituales.

- **Resumen** muestra restaurantes, plan activo, cuota mensual y eventos.
- **Planes** edita componentes y ofrece duplicar antes de tocar un plan reutilizado.
- **Suscripciones y pools** asigna uno o varios restaurantes; al guardar se mueve la membresía para mantener la unicidad.
- **Consumo** permite crear, editar y borrar eventos históricos con auditoría. Los contratos Stripe calculan sus excesos con las condiciones conservadas y excluyen eventos demo; los ciclos cerrados no se recalculan al editar un evento.
- **Pagos** crea enlaces de Checkout para contrataciones pendientes, muestra facturas, permite bajas inmediatas o al vencimiento y reintenta operaciones. Stripe Tax queda desactivado por defecto. Sigue el [tutorial de suscripciones y pagos](../../docs/tutorial-suscripciones-y-pagos.md) para claves, webhook, permisos SQL y activación fiscal.
- **Auditoría** conserva antes/después y `batch_id` para cascadas.
- **Cuenta** permite rotar la contraseña; al cambiarla se invalidan las sesiones anteriores.
- **Configuración → Variables de entorno de Cloud Run** carga las variables declaradas en cada servicio Cloud Run. **Actualizar desde Google Cloud** vuelve a consultar el servicio seleccionado y descarta los cambios locales tras confirmación. El catálogo completa las variables productivas ausentes y las muestra como
  pendientes de declarar; también se conservan claves adicionales. Si falta `TWILIO_WHATSAPP_FROM_NUMBER` en Alchi Burger, el panel ofrece añadirla. Guardar sustituye el conjunto de variables del contenedor principal, espera la nueva revisión y sincroniza sus variables e imagen con el Job económico correspondiente. El panel rechaza WhatsApp activo sin remitente para evitar que el backend deje de estar preparado. Si el Job todavía no existe, muestra una advertencia sin revertir el servicio.
- **Restaurantes → Documentos** muestra los archivos de contexto de cada restaurante. Permite abrir PDF, editar texto, crear `.txt` y eliminar documentos con comprobación de versión y auditoría. Los cambios llegan a conversaciones nuevas sin reiniciar el backend.
- **Restaurantes → Configuración** permite editar todas sus secciones, incluso vacías, y guardar un único borrador con **Guardar y desplegar**. La auditoría conserva snapshots antes/después, versiones de archivos y un `batch_id` común. El despliegue reutiliza la imagen y las variables actuales del servicio, crea una revisión con un marcador nuevo y envía el 100 % del tráfico a la última revisión. No reconstruye la imagen, ejecuta migraciones ni modifica el Job económico, pues sus variables e imagen se mantienen.
- Los archivos, incluidos los cambios de texto, quedan en el borrador hasta guardar. El límite total es 4 MiB por petición. Los PDF se consultan o sustituyen, los TXT/Markdown se editan y los WAV pueden escucharse y sustituirse. Las variantes de la voz efectiva se guardan en `audio/buenos_dias`, `audio/buenas_tardes` y `audio/buenas_noches` cuando la ruta base termina en `/greeting.wav`; una variante ausente conserva el respaldo del WAV general. Los PDF se validan con un parser real y tienen un límite de 200 páginas.
- Los enlaces de variables seleccionan el servicio por `RESTAURANT_ID`. La duración efectiva procede exclusivamente de PostgreSQL y se edita en la configuración del restaurante. Las variables históricas de duración se han retirado tras trasladar sus valores efectivos con auditoría. El número máximo del restaurante y `ASSISTANT_MAX_PARTY_SIZE` son controles distintos. Las plantillas locales de WhatsApp tampoco modifican las plantillas aprobadas de Twilio identificadas por sus Content SID.
- Si aparece **Guardado; despliegue pendiente/fallido**, usa **Consultar / reintentar despliegue**. La intención queda auditada antes de solicitar la revisión y su marcador permite recuperar el estado si se pierde la respuesta. Un reintento de una operación en curso no repite el guardado ni crea otra revisión; un intento fallido recibe un marcador nuevo. La confirmación de éxito exige revisión lista, todo el tráfico en ella y `/health/ready` correcto. Para roles personalizados, añadir `run.operations.get` a los permisos de Cloud Run existentes.
- Un conflicto de versión de datos, checksum o generación requiere recargar y revisar el borrador. Si falla el guardado SQL o la auditoría, el panel intenta restaurar los archivos sin sobrescribir otras ediciones. Un fallo de restauración se muestra con sus rutas y requiere revisar Storage antes de reintentar. Quitar recursos conserva los objetos; eliminar una mesa borra también sus asignaciones a reservas, incluso si tiene historial. Eliminar ubicaciones con historial se rechaza. Las mesas con reservas futuras no admiten reducir capacidad. Un restaurante marcado como inactivo se guarda sin desplegar y no detiene automáticamente instancias existentes.

El importe mostrado es cuota fija por los meses del ciclo más exceso sobre las unidades incluidas. Los contratos Stripe cobran pagos reales cuando se configura la integración; los contratos locales siguen siendo informativos. Las bajas no bloquean automáticamente voz, SMS ni WhatsApp.

## Límite de conexión de voz

Se edita en **Restaurantes → Configuración → Conexión de llamadas**. Introduce
segundos enteros entre 1 y 3600 y pulsa **Guardar y desplegar**. Para permitir
llamadas de hasta una hora, usa 3600. El valor de Cloud Run se muestra junto al
solicitado; el límite se aplica a todas las solicitudes del servicio, incluida la
conexión de audio, y no sustituye los temporizadores de silencio o de respuesta.

Este ajuste pertenece a `template.timeout` de Cloud Run v2, no a una variable de
entorno ni a una columna PostgreSQL. El despliegue conserva imagen, contenedores
y variables, y verifica el límite además de revisión, tráfico y salud. El rol
actual `run.services.update` es suficiente. Una edición concurrente de Cloud Run
exige recargar; una configuración guardada puede consultarse o reintentarse sin
volver a escribir los datos. Un restaurante inactivo conserva el objetivo en su
guardado auditado hasta activarlo. Un guardado posterior invalida los lotes
anteriores, incluso cuando solo cambió este límite.

Los despliegues de imagen del backend deben conservar este valor; no añadir un
`--timeout` fijo al workflow que sobrescriba la selección del restaurante.

## Cambios manuales SQL

Voz (`GEMINI_LIVE_VOICE`), saludo (`SALUDO_GRABACION`) y transferencia se
gestionan exclusivamente en Configuración → Variables de entorno de Cloud Run. Ya no se aplican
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
- Si una migración falla, consulta la ejecución del job `alchify-migrate-economics` y sus logs antes de reintentar.
- Revocar el acceso del panel consiste en quitar `roles/iam.workloadIdentityUser` al principal WIF o desactivar `admin_users.active`; no es necesario tocar reservas ni otras tablas operativas.
- Las credenciales iniciales de ejemplo son solo para preparación local.
  Rotarlas antes de exponer el panel; no documentar contraseñas reales ni asumir
  que el valor de un seed continúa vigente en producción.


## Pedidos: configuración y límites del panel

En **Configuración → Variables de entorno de Cloud Run**, seleccionar el servicio,
actualizar desde Google Cloud y abrir **Pedidos**. Hay nueve políticas y seis
Content SID, con búsqueda por clave y descripción. Editar `true`/`false` o el
mínimo en euros con punto decimal y pulsar **Guardar y desplegar**.

Activación, revisión manual y avisos se separan por recogida/domicilio. El mínimo
es común. Las políticas solo proceden del entorno, sin overrides de BD. Los
cuatro avisos pueden quedar apagados mientras se obtienen plantillas aprobadas;
esto no apaga el chatbot ni los eventos en la app. El panel valida formato de
SID y dependencias, no la aprobación en Twilio. Rellenar SID no activa los avisos.

El canal `MESSAGE_CHANNEL` es compartido con reservas. Los horarios y excepciones
de cocina se editan en **Restaurantes → Configuración** y afectan a ambos flujos.
`pedidos.md` aporta condiciones propias, nunca otro mínimo o precios autorizados.
Prompt, instrucciones y recursos se publican mediante su configuración auditada.

El panel no incluye catálogo de productos ni bandeja operativa de pedidos.
Usar **Aplicación del personal → Ajustes → Carta** para productos/precios y
**Avisos** para aceptar, rechazar o avanzar. El detalle de llamada del administrador
muestra referencia, modalidad, estado y total de pedidos asociados a esa llamada;
no es un listado general de pedidos ni su pantalla de gestión.

Cloud Scheduler del dispatcher se gestiona en Google Cloud, no desde este panel;
crear uno por restaurante y verificar ejecución cada minuto. No confundirlo con
el Job económico, que sí se sincroniza al guardar entorno. Las instrucciones de
alta están en [alta-nuevo-cliente.md](../../docs/alta-nuevo-cliente.md).
