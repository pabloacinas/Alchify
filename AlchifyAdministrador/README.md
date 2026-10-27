# Alchify Administrador

Referencia revisada el 27/10/2026. Las revisiones citadas en las secciones de
funciones indican cuándo se introdujeron; no son una instrucción para fijar un
head antiguo. Consultar el modelo de datos y las migraciones actuales antes de publicar.

Panel interno para gestionar planes, suscripciones, pools, consumo y configuración runtime de restaurantes Alchify. La aplicación es una app independiente de Next.js; Cloud SQL y Cloud Run se administran exclusivamente desde Server Components/Server Actions.

El guardado de variables admite únicamente `ALCHIFY_MODE=complete` o
`integrated`, sin convertir modos antiguos. La confirmación manual de nuevas
reservas de IA se controla por separado con `RESERVATIONS_REQUIRE_CONFIRMATION`.

En Restaurantes → Configuración, el botón Activar/Desactivar solicitudes abre
un modal explicativo y guarda el ajuste al confirmar. Comparte la política
persistente con la aplicación, registra auditoría y no requiere desplegar una
revisión. El valor de Cloud Run se hereda hasta la primera edición. Requiere
la migración backend `f1b4c5d6e7a8` antes de publicar esta funcionalidad.

## Desarrollo local

Utiliza Node.js 24, también declarado en `package.json` para el runtime de Vercel y la validación de PDF.

1. Copia `.env.example` a `.env.local`.
2. Para desarrollo rápido, define `DATABASE_URL` con una base de datos de pruebas y `ADMIN_SESSION_SECRET` con un secreto aleatorio de al menos 32 caracteres.
3. Ejecuta `npm install` y `npm run dev`.

En local la migración de `Restaurantes/RestaurantesBackend` debe estar aplicada antes de iniciar sesión. El usuario inicial es `alchify` / `alchify`; cámbialo desde **Cuenta**.

## Modelo y reglas

- `billing_plans` y `billing_plan_components` son el catálogo editable.
- `billing_subscriptions` fija fecha de alta, periodicidad (1–120 meses) y estado.
- `billing_subscription_restaurants` permite un restaurante por suscripción activa o varios dentro de un pool.
- `billing_usage_events` es histórico CRUD; cada evento debe pertenecer a un restaurante miembro.
- `admin_users` mantiene Argon2id, intentos fallidos, bloqueo de 15 minutos y versión de sesión.
- `admin_audit_log` es append-only para el rol de aplicación: cada mutación guarda antes/después. Los borrados físicos incluyen snapshots y un `batch_id` común para las cascadas.

Los planes no bloquean llamadas, SMS, WhatsApp ni otros servicios. Los acuerdos locales son informativos. Las nuevas contrataciones Stripe conservan sus condiciones, permiten generar Checkout y cobran la cuota anticipada más los excesos del ciclo anterior al renovar. Stripe Tax es opcional y está desactivado por defecto. Consulta el [tutorial de suscripciones y pagos](../docs/tutorial-suscripciones-y-pagos.md) para configuración, enlaces, bajas y facturas.

## Producción en Vercel

El proyecto Vercel recomendado es `alchify-administrador`, con región de Functions `cdg1` y dominio `admin.alchify.co`. Configura como variables de producción los valores de `.env.example` usando OIDC de Vercel y Workload Identity Federation de Google; no subas claves JSON de servicio.

Variables esenciales: `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`, `GCP_WORKLOAD_IDENTITY_POOL_ID`, `GCP_WORKLOAD_IDENTITY_POOL_PROVIDER_ID`, `GCP_SERVICE_ACCOUNT_EMAIL`, `GCP_RUN_REGION`, `INSTANCE_CONNECTION_NAME`, `IAM_DB_USER`, `DB_NAME` y `ADMIN_SESSION_SECRET`.

La sección **Configuración → Variables de entorno de Cloud Run** lee las variables declaradas directamente en los servicios de Cloud Run y permite actualizar la vista desde Google Cloud, añadir variables ausentes y sustituir el conjunto completo. Cada guardado crea una nueva revisión; WhatsApp activo exige un remitente configurado. Si el restaurante tiene un Job de reconciliación económica conocido, el panel sincroniza también su imagen y variables para que Twilio y la base de datos usen exactamente la misma configuración. La identidad WIF del administrador necesita permisos para `run.services.get`, `run.services.list`, `run.services.update`, `run.jobs.get` y `run.jobs.update`, además de `iam.serviceAccounts.actAs` sobre la cuenta de servicio del Job. La concesión limitada a la cuenta concreta se explica en [la guía operativa](docs/operacion.md); no se usa Secret Manager para este flujo.

En **Restaurantes → Documentos** se pueden consultar los recursos `context_document`, abrir PDF, editar `.txt`/`.md`, crear `.txt` y eliminar documentos. El panel usa `restaurant_resources` y el bucket que declara el servicio Cloud Run del restaurante; cada cambio queda en `admin_audit_log` y se aplica a las nuevas conversaciones del asistente. La identidad WIF del administrador necesita `roles/storage.objectUser` en cada bucket de recursos que deba administrar. Limita el permiso a esos buckets.

En **Restaurantes → Configuración** se editan los datos generales, saludos y plantillas SMS/WhatsApp, horarios semanales, excepciones por fecha, ubicaciones, mesas y recursos. **Guardar y desplegar** guarda todo el borrador con auditoría en una transacción y crea una revisión del servicio que declara el `RESTAURANT_ID` correspondiente. Conserva su imagen y variables, y dirige el tráfico a la nueva revisión; el panel confirma el resultado únicamente después de verificar revisión lista y `/health/ready`. Los cambios de datos generales y documentos pueden hacerse visibles antes de terminar la revisión. Si falla el despliegue, los datos siguen guardados y se puede consultar o reintentar, también después de recargar la página.

Los recursos permiten editar TXT/Markdown, subir o sustituir PDF y WAV, y gestionar el WAV general y las tres variantes de la voz configurada. El conjunto de archivos y configuración admite 4 MiB por petición; los PDF deben ser legibles, sin contraseña y de hasta 200 páginas. El checksum y el tipo de contenido se calculan a partir del archivo. Quitar un recurso elimina su registro, pero conserva el objeto de Storage para recuperación. La edición usa generaciones de Storage para evitar sobrescrituras concurrentes y restaura los archivos si falla la transacción o la auditoría SQL.

Voz, modo de saludo, transferencia, bucket, límite comercial de comensales del asistente y plantillas de Twilio enlazan a **Configuración → Variables de entorno de Cloud Run**, con el servicio seleccionado por `RESTAURANT_ID` y la variable destacada. La duración se edita en minutos y se guarda exclusivamente en PostgreSQL; las antiguas variables de duración se han retirado. El saludo inicial y la despedida telefónica son editables, pero se indica que el flujo de voz actual no los consume. Quitar una mesa y guardar elimina físicamente la mesa y sus asignaciones a reservas; las reservas permanecen registradas. Se admite inventario vacío. El traslado de mesas con historial sigue restringido. Marcar un restaurante como inactivo guarda el estado sin desplegar ni detener las instancias existentes.

La consulta de operaciones de despliegue requiere también `run.operations.get` si se utiliza un rol personalizado. La gestión de archivos exige un bucket y no admite servicios que carguen recursos locales con `RESTAURANT_ASSETS_DIR`. Estas funciones no cambian el esquema ni requieren nuevas migraciones.

## Pruebas de configuración

En **Restaurantes → Configuración → Conexión de llamadas**, el **Límite de conexión
de voz (segundos)** edita el tiempo máximo de solicitud de Cloud Run, incluida la
conexión WebSocket telefónica. Acepta enteros de 1 a 3600; 300 son cinco minutos y
3600 son sesenta. Lee el valor real del servicio y se aplica con **Guardar y
desplegar**, sin cambiar la imagen ni las variables. No modifica los silencios ni
la espera entre turnos. El borrador solicitado y el valor aplicado se distinguen;
una edición de un restaurante inactivo queda pendiente hasta su activación. La
auditoría conserva antes/después y el objetivo del despliegue, recuperable tras
recargar. El éxito exige que Cloud Run haya aplicado también el límite pedido.

En **Restaurante y reservas**, `MIN_BOOKING_NOTICE_MINUTES` configura la
**Antelación mínima de reserva automática** para voz y WhatsApp. Acepta enteros
no negativos; ausente, vacío o `0` desactiva la restricción. Por ejemplo, `60`
exige al menos una hora al confirmar. El bot ofrece alternativas y, en voz,
puede ofrecer transferencia con aceptación del cliente. No exige revisión de
reservas ni afecta a las introducidas por el personal. Guardar la variable
crea una revisión de Cloud Run mediante el flujo habitual de Infraestructura.

Infraestructura agrupa las variables por ámbito, con etiquetas y descripciones en español y búsqueda por clave, etiqueta o descripción. Muestra los ajustes productivos ausentes como pendientes; las credenciales opcionales de Expo y cuenta de voz pueden incorporarse con **Añadir variable**. Las opciones locales no se proponen en producción. Sus propuestas proceden del catálogo del backend (`alchify/environment-catalog.json`), copiado en `src/lib/environment-catalog.json` y comprobado por las pruebas backend. Guardar completa los ajustes productivos, elimina las variables retiradas y omite opciones locales o avanzadas vacías, conservando los demás valores. El workflow backend realiza la misma operación en los tres servicios y sincroniza sus jobs económicos.

`ASSISTANT_MAX_PARTY_SIZE=20` impide reservas automáticas desde 20 personas inclusive. `0` o vacío desactiva esta política. El máximo general se guarda en `restaurantes.max_party_size`; la variable histórica `MAX_PARTY_SIZE` se ha retirado. Las credenciales opcionales y las alternativas de conexión pueden estar declaradas vacías: esto conserva las reglas de herencia del runtime. `PORT` y `K_*` los proporciona Cloud Run; las credenciales iniciales de seed pertenecen al job de migraciones, no al runtime del restaurante.

`npm test` incluye pruebas de validación, permisos, interfaz, Cloud Run y Storage simulados, además de SQL contra PostgreSQL efímero en memoria mediante PGlite. Su fixture reducido reproduce los contratos relevantes de las migraciones del backend y se crea únicamente en el esquema `alchify_configuration_test`; no es un segundo sistema de migración y nunca usa `DATABASE_URL`. Esta comprobación no sustituye las pruebas de Alembic ni la verificación operativa con Cloud SQL/Cloud Run reales.

Un alta vacía como Artesa Ferrol puede permanecer inactiva, sin inventario ni recursos,
para completarse desde el panel. Su servicio conserva el marcador
`alchify.co/onboarding=pending`, que lo excluye temporalmente del destino `all`
del workflow. **Guardar y desplegar**, después de completar y activar el
restaurante, elimina ese marcador sin cambiar el resto de la configuración;
la confirmación sigue exigiendo revisión lista y `/health/ready` correcto.

El despliegue de backend/migración se hace primero para que `EXPECTED_SCHEMA_REVISION` coincida con Alembic. Publica después este panel mediante la integración Git de Vercel y comprueba login, lectura de restaurantes, escritura auditada y permisos negativos.

## Operación segura

El acceso es público y se protege únicamente con la cookie de sesión y la contraseña configurada. Aunque la cookie es `HttpOnly`, `Secure` y `SameSite=Strict` (8 horas), la credencial inicial es conocida: rota la contraseña y limita el acceso de red en una capa externa si el panel se va a compartir.

## Fechas y zonas horarias

Los instantes se persisten y transportan en UTC y se muestran en la zona del
dispositivo. Los horarios y entradas de reserva siguen el calendario del
restaurante. Véase [la política de fechas](../docs/politica-fechas.md).

## Límites de reservas del asistente

La migración `a2c5d6e7f8b9` permite editar desde Configuración general (app) y Restaurantes → Configuración (administrador) el máximo inclusivo de personas por reserva del asistente (llamadas y WhatsApp; 0 desactiva el límite) y la antelación mínima de reserva automática en minutos. Desactivarla aplica 0 conservando los minutos. Se heredan las variables de entorno hasta la primera edición: el umbral histórico ASSISTANT_MAX_PARTY_SIZE=20 equivale a máximo 19. No cambia el máximo general del restaurante. Los ajustes se consultan en cada operación, se auditan y rechazan ediciones concurrentes. El personal y las solicitudes pendientes de aprobación mantienen sus reglas. Publicar migración/backend antes de las interfaces.

## Pedidos de restaurantes

Infraestructura incluye el grupo Pedidos con las nueve variables `ORDERS_*` y
los seis Content SID. Se aplican por revisión Cloud Run; no hay override en BD.
El mínimo admite euros no negativos con punto y hasta dos decimales. Al activar
avisos cuyo canal principal es WhatsApp se exigen los SID correspondientes.
El detalle de llamadas muestra pedidos asociados sin reutilizar los campos de
reserva. Durante el despliegue admite la ausencia temporal de las tablas nuevas.


El acceso actual es el menú **Configuración**, pantalla **Variables de entorno de
Cloud Run**, no una pestaña nueva de pedidos dentro de la ficha del restaurante.
Seleccionar servicio → Actualizar desde Google Cloud → grupo Pedidos → Guardar y
desplegar. Se usan campos de texto, `true`/`false` y mínimo con punto decimal.
El panel no verifica la aprobación de Twilio ni crea plantillas o Scheduler.
No mantiene productos ni realiza decisiones de pedido: son funciones de la app.
Consultar [la guía operativa](docs/operacion.md), [modelo de datos](../docs/modelo-de-datos.md)
y [pruebas](../docs/pruebas.md). El nombre visible El Alquimista corresponde al
identificador técnico `alchi-burger`; no cambiar el tenant al editar su nombre.
