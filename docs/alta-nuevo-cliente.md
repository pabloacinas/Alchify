# Alta de un nuevo cliente

Este tutorial describe cómo incorporar un restaurante nuevo reutilizando la
misma base PostgreSQL, la misma imagen Docker y la misma aplicación Alchify.
Revisado el **27 de octubre de 2026** contra código, migraciones, catálogos,
clientes y workflows. El identificador técnico `alchi-burger` se utiliza también
para el restaurante de ejemplo El Alquimista; el nombre visible no cambia el tenant. Para el alta de La Chalana
con infraestructura copiada y configuración vacía, consulta
[alta-la-chalana.md](alta-la-chalana.md).
Para el alta vacía de Artesa Ferrol con el flujo de pedidos preparado, consulta
[alta-artesa-ferrol.md](alta-artesa-ferrol.md).

Cada restaurante tiene:

- un registro propio en `restaurantes`;
- ubicaciones, mesas, horarios, recursos y un único usuario compartido en
  `app_users`;
- un bucket de Cloud Storage;
- un servicio independiente de Cloud Run;
- un número de Twilio y sus webhooks;
- una entrada de enrutamiento en la aplicación desplegada en Vercel.

Las altas nuevas de esta guía usan `ALCHIFY_MODE=complete`. El modo
`integrated` permanece en código como compatibilidad obsoleta; no es una opción
para la nueva funcionalidad de pedidos ni se amplía en este procedimiento.

No se crea un usuario PostgreSQL por cliente. Todos los servicios usan por
ahora el usuario PostgreSQL administrativo `alchify`. El usuario de los
camareros pertenece a `app_users` y es distinto del usuario de PostgreSQL.

La copia de un servicio no crea automáticamente el tenant, el bucket, el usuario,
la suscripción, el Job económico ni el enrutamiento de la app.

Un alta deliberadamente vacía permanece inactiva hasta configurar ubicación,
horario de cocina y prompt. El backend no queda listo ni admite login mientras
falten estos datos. Usa los defaults obligatorios del esquema para duración y
máximo, y deja vacíos textos, colecciones y recursos según el alcance pedido.
La Chalana y Artesa Ferrol usan la anotación `alchify.co/onboarding=pending` para quedar fuera de
`all` hasta su activación desde el administrador; las comprobaciones de salud
siguen siendo obligatorias para los despliegues de servicios configurados.

## 1. Elegir los identificadores

Usa un slug estable, en minúsculas y sin espacios. En este ejemplo:

```powershell
$RestaurantId = "nuevo-restaurante"
$AppUsername = "nuevo-restaurante"
$RestaurantName = "Nuevo Restaurante"
$ServiceName = "alchify-$RestaurantId"
$BucketName = "alchify-$RestaurantId-assets"
```

El nombre de usuario debe ser único entre todos los clientes de Alchify. La
aplicación lo utiliza internamente para decidir a qué servicio Cloud Run enviar
el login. No muestra la lista de restaurantes en pantalla.

### 1.1. Elegir el alcance del alta

Antes de crear recursos, concreta si se prepara un restaurante listo para
operar, una copia provisional de configuración o un alta vacía para completar
desde el administrador. Confirma usuario/contraseña, datos que se copiarán,
suscripción (o ninguna), canales y publicación de la app/panel. Concreta también
recogida/domicilio, revisión manual, mínimo común, productos admitidos y avisos
al cliente; no heredes la política comercial de la demo por copiar su servicio.

Para un **alta vacía**, aplica estas diferencias al resto de la guía:

- Crea el tenant con `active=false`, nombre e identidad propios y un usuario
  de personal. Deja vacíos nombre del asistente, contacto, mensajes, horarios,
  excepciones, ubicaciones, mesas y recursos. No asignes una suscripción si
  no se ha pedido. Crea el bucket, pero no copies archivos del origen.
- Conserva los defaults obligatorios del esquema: duración 60 minutos,
  máximo 40 personas, `Europe/Madrid`, `es-ES` y numeración global. No son
  datos confirmados del restaurante; deben revisarse antes de activarlo.
  El bootstrap de manifiestos exige campos no vacíos, por lo que este caso
  requiere una transacción administrativa adaptada, sin DDL, con auditoría
  y contraseña almacenada únicamente como hash Argon2id.
- Copia imagen, credenciales y configuración técnica. Vacía los teléfonos,
  remitentes, caller ID, Content SID y contacto propios del restaurante.
  Configura `MESSAGE_CHANNEL=none`, `SMS_ENABLED=false`,
  `WHATSAPP_ENABLED=false`, `WHATSAPP_CHATBOT_ENABLED=false` y
  `CALL_TRANSFER_ENABLED=false` mientras falten sus datos. Conserva también
  `ORDERS_PICKUP_ENABLED=false` y `ORDERS_DELIVERY_ENABLED=false`; deja vacía
  la carta y los seis Content SID de pedidos hasta configurarlos expresamente. Documenta las
  diferencias respecto al origen sin imprimir credenciales.
- Registra el servicio y Job en el workflow y el administrador, y el usuario
  en ambas fuentes de enrutamiento de la app. Añade la anotación de revisión
  `alchify.co/onboarding=pending` y adapta la selección de `all` para omitir
  **ese servicio** mientras tenga el marcador. La selección actual solo
  implementa esta excepción para La Chalana y Artesa Ferrol: el marcador por sí solo no
  añade automáticamente la excepción a futuros restaurantes.
- Verifica infraestructura, permisos, bucket vacío, usuario, ausencia de datos
  ajenos y coherencia servicio/Job. `/health/live` debe responder 200; el 503
  de `/health/ready` es esperado mientras esté inactivo. La ruta de login puede
  publicarse, pero el login y las pruebas de reservas/canales quedan pendientes.

Para activarlo desde **Restaurantes → Configuración**, completa nombre del
asistente, email válido, duración/máximo, ubicación, horario de cocina y un
prompt principal habilitado. Añade mesas, documentos e instrucciones según
su operación. Marca **activo** y usa **Guardar y desplegar**: el administrador
retira el marcador y exige readiness correcto. Configura canales desde
**Configuración → Variables de entorno de Cloud Run** y webhooks desde Twilio. Si eliges saludo pregrabado,
debes subir también su WAV; el saludo dinámico no lo exige.

## 2. Preparar los recursos

Crea una carpeta local con esta estructura:

```text
alchify-nuevo-restaurante-assets/
├── prompts/
│   └── system.md
├── instructions/
│   └── restaurant.md
├── context/
│   ├── carta.pdf
│   ├── horario.md
│   └── pedidos.md                 # si ofrece recogida/domicilio
└── audio/                         # solo para saludo pregrabado
    └── greeting.wav
```

Solo los restaurantes con `SALUDO_GRABACION=false` necesitan
`audio/greeting.wav` o sus variantes por voz. Con saludo dinámico
(`SALUDO_GRABACION=true`) el runtime omite la carga de `greeting_audio`;
un alta nueva puede prescindir del recurso y de los WAV. Una copia puede
conservarlos para usar posteriormente el saludo pregrabado.

Revisa antes de continuar:

- que el prompt solo use placeholders admitidos por el backend;
- que los documentos se abran correctamente;
- que el horario de reservas también esté estructurado en la base de datos;
- si se usa saludo pregrabado, que `greeting.wav` sea válido y definitivo.

### 2.1. Contexto y capacidades

El prompt de producción debe permitir las gestiones que tengan herramientas
habilitadas. No copiar una prohibición antigua de «tomar pedidos» o «reparto».
Si se quiere ofrecer reservas y pedidos al saludar, indicarlo brevemente en
`system.md`; antes de solicitar confirmación, pedir que diga el total en euros
que devuelve la herramienta y repita el total después de cambiar la comanda.
No inventar frases de aceptación/preparación antes del resultado del registro.

`instructions/restaurant.md` y `context/pedidos.md` contienen particularidades:
punto de recogida, envases, condiciones y tiempos orientativos. No repetir en
ellos la máquina de estados ni mantener un mínimo numérico que contradiga el
entorno. La carta documental no autoriza productos ni precios. El horario de
cocina y sus excepciones se mantienen en BD.

Al editar un restaurante existente, leer primero los objetos GCS realmente
registrados, no asumir que una carpeta local es la versión publicada. Registrar
el SHA-256 actualizado en `restaurant_resources`, guardar auditoría y publicar
una revisión si cambia prompt o instrucciones. Usar el administrador realiza
estas operaciones con control de concurrencia.

## 3. Crear el bucket y subir los archivos

Desde `Restaurantes/RestaurantesBackend`:

```powershell
$ProjectId = "alchify"
$Region = "europe-southwest1"
$RuntimeServiceAccount = "alchify-runtime@$ProjectId.iam.gserviceaccount.com"

gcloud config set project $ProjectId

gcloud storage buckets create "gs://$BucketName" `
  --location=$Region `
  --uniform-bucket-level-access

gcloud storage buckets add-iam-policy-binding "gs://$BucketName" `
  --member="serviceAccount:$RuntimeServiceAccount" `
  --role="roles/storage.objectViewer"
```

Si el restaurante utilizará Ajustes → Documentos, concede
`roles/storage.objectUser` **en ese bucket**, que permite leer,
crear, sustituir y borrar objetos:

```powershell
gcloud storage buckets add-iam-policy-binding "gs://$BucketName" `
  --member="serviceAccount:$RuntimeServiceAccount" `
  --role="roles/storage.objectUser"
```

Verifica una creación, edición y eliminación de prueba. El permiso
`roles/storage.objectViewer` anterior no basta para guardar documentos y se
puede retirar después de conceder el nuevo rol.

El mismo permiso de escritura es necesario para el menú del día y los fondos
de planos. Concede también `roles/storage.objectUser` en el bucket nuevo a
`alchify-admin-vercel@alchify.iam.gserviceaccount.com`, para editar recursos
desde el administrador. La cuenta runtime necesita `roles/aiplatform.user`
para la transcripción del menú y los modelos Vertex; comprueba el permiso si
eliges una cuenta distinta de la compartida.

Sube únicamente las rutas utilizadas por el restaurante. Omite esta subida
en el alta vacía:

```powershell
gcloud storage rsync ".\alchify-nuevo-restaurante-assets\prompts" "gs://$BucketName/prompts" --recursive
gcloud storage rsync ".\alchify-nuevo-restaurante-assets\instructions" "gs://$BucketName/instructions" --recursive
gcloud storage rsync ".\alchify-nuevo-restaurante-assets\context" "gs://$BucketName/context" --recursive
gcloud storage cp ".\alchify-nuevo-restaurante-assets\audio\greeting.wav" "gs://$BucketName/audio/greeting.wav"
```

El último comando solo se ejecuta si ese WAV existe y se necesita. Para una
copia provisional de Alchi Burger, copia sus recursos a un bucket independiente
y conserva rutas y checksums del manifiesto. No apuntes ambos restaurantes al
bucket original: una edición posterior afectaría a los dos. Los fondos de planos
usan `floor-plans/<restaurant-id>/`; si se copian planos, cambia el prefijo del
objeto y su referencia `ubicaciones.plano_fondo` de forma coherente.

## 4. Dar de alta los datos

No es necesario ejecutar Alembic para incorporar un restaurante si la base ya
está en la última revisión. Alembic solo se ejecuta cuando cambia el esquema.

Usa como plantilla:

- `scripts/restaurant.manifest.example.json` para conocer todos los campos;
- `scripts/bootstrap_restaurant.py` para aplicar ese manifiesto;
- `scripts/caprichos_onboarding.sql` como referencia histórica de una
  transacción; no ejecutarlo sin adaptar al esquema actual.

El SQL histórico de Caprichos usa `ON CONFLICT (restaurant_id, id)` en mesas.
El esquema actual identifica mesas por `pk` y su clave única visible es
`(restaurant_id, ubicacion_id, id)`. No copies sus PK al nuevo tenant.
El manifiesto admite `numeracion_por_zona`; el bootstrap no copia geometría
ni fondos de plano, y sustituye horarios, excepciones y recursos del tenant.
No lo reapliques sobre un cliente editado sin revisar esa sustitución.

Para un alta con configuración operativa, el SQL nuevo debe incluir:

1. `restaurantes` con `id=$RestaurantId`;
2. `ubicaciones` y `mesas` con el mismo `restaurant_id`;
3. periodos `opening` y `kitchen` en `restaurant_schedule_periods`;
4. los objetos del bucket en `restaurant_resources`;
5. una fila en `app_users` con `username=$AppUsername`.

Incluye también las excepciones de horario existentes cuando se clone un
restaurante. La duración y el máximo general se guardan en
`restaurantes.reservation_duration_minutes` y `restaurantes.max_party_size`.
Las antiguas variables `RESERVATION_DURATION_*` y `MAX_PARTY_SIZE` están
retiradas; `ASSISTANT_MAX_PARTY_SIZE` sigue siendo un límite independiente
del bot, aplicado desde el umbral inclusive.

Una copia inicial reutiliza la configuración, pero empieza sin reservas,
pedidos ni líneas históricas, llamadas, clientes, sesiones, notificaciones, dispositivos push ni consumo
histórico de Alchi Burger. Crea un usuario propio; no copies sus sesiones.
La pertenencia a una suscripción se configura por separado desde el
administrador. El seed de ejemplos solo contempla los tres restaurantes
existentes y no asigna automáticamente un plan al restaurante nuevo.

Genera el hash de la contraseña sin escribir la contraseña en el repositorio:

```powershell
$PasswordHash = & .\venv\Scripts\python.exe -c `
  "from getpass import getpass; from alchify.auth.security import hash_password; print(hash_password(getpass('Contraseña de la aplicación: ')))"
```

La inserción del usuario debe usar el hash:

```sql
INSERT INTO app_users (restaurant_id, username, password_hash, active)
VALUES ('nuevo-restaurante', 'nuevo-restaurante', '__PASSWORD_HASH__', true)
ON CONFLICT (restaurant_id, username) DO UPDATE SET
    password_hash = EXCLUDED.password_hash,
    active = true,
    failed_login_attempts = 0,
    locked_until = NULL,
    updated_at = now();
```

Sustituye `__PASSWORD_HASH__` por el valor generado y ejecuta el SQL desde
Cloud SQL Studio sobre:

```text
Instancia: alchify-database
Base de datos: alchify
Usuario PostgreSQL: alchify
```

No guardes la contraseña en el SQL ni en Git.

### 4.1. Carta estructurada

Si habrá pedidos, cargar la carta después de aplicar el esquema vigente. El
bootstrap de manifiestos **no importa productos**: hacerlo desde **Aplicación
del personal → Ajustes → Carta** o mediante una carga administrativa auditada
con `restaurant_id` explícito y comprobación posterior de nombres/precios.
No convertir esta carga en otra migración ni copiar pedidos del restaurante origen.

- Registrar nombre, precio final en céntimos, descripción y aliases cuando proceda.
- Separar variantes de precio, por ejemplo botella/copa, en productos distintos.
- Marcar `activo` según la vigencia y `disponible_para_pedidos` según la operación.
  Los nuevos productos empiezan desmarcados para pedidos.
- Se puede digitalizar toda la carta dejando menús o bebidas de sala como «Solo carta».
- Definir con el restaurante qué productos y formatos admite para pedidos;
  no deducir ingredientes, variantes, formatos o importes que falten.
- Una carga repetida debe detectar coincidencias antes de escribir. Conservar
  el lote y auditoría, verificar los datos y no modificar otros tenants.

Ver [modelo de datos](modelo-de-datos.md) y [Pedidos](pedidos.md).

## 5. Reutilizar la imagen del backend

Obtén el digest que ya está funcionando en Alchi Burger:

```powershell
$ExistingService = "alchify-alchi-burger"

$LatestRevision = gcloud run services describe $ExistingService `
  --project=$ProjectId `
  --region=$Region `
  --format="value(status.latestReadyRevisionName)"

$RuntimeImage = gcloud run revisions describe $LatestRevision `
  --project=$ProjectId `
  --region=$Region `
  --format="value(status.imageDigest)"

$RuntimeImage
```

El nuevo servicio debe usar exactamente ese digest. No se construye una imagen
específica para el cliente.

`spec.containers[0].image` puede ser una etiqueta; `status.imageDigest` es
la imagen resuelta de la revisión lista. Comprueba que esa revisión recibe
el tráfico y que no hay otro despliegue en curso antes de copiar su entorno.

## 6. Crear el servicio Cloud Run

En Google Cloud Console abre Cloud Run, selecciona el servicio origen y usa
**Copiar**. El [procedimiento oficial de copia](https://docs.cloud.google.com/run/docs/managing/services#copy-a-service)
también permite exportar YAML y cambiar el nombre antes de crear el servicio.
Un archivo exportado contiene credenciales: úsalo fuera del repositorio y
elimínalo al terminar. Antes de desplegar la primera revisión:

1. usa `$ServiceName` como nombre y `europe-southwest1` como región;
2. selecciona `$RuntimeImage` como imagen;
3. permite el acceso no autenticado;
4. configura la cuenta de servicio `alchify-runtime`;
5. añade la conexión Cloud SQL
   `alchify:europe-southwest1:alchify-database`;
6. conserva todas las variables de la revisión lista de
   `alchify-alchi-burger`, incluidos valores vacíos, credenciales opcionales y
   claves adicionales al catálogo; si hay referencias a secretos, consérvalas;
7. conserva CPU, memoria, concurrencia, escalado de servicio y de revisión,
   timeout, puerto, probes, ingress, Cloud SQL y cuenta de servicio del origen.

Para una copia exacta no sustituyas estos ajustes por valores históricos de
esta guía. El 12 de octubre Alchi Burger usa 1 CPU, 512 MiB, concurrencia 80,
mínimo 0, máximo 20 instancias y timeout de 300 segundos. Vuelve a consultarlos
durante el alta. No reutilices el nombre de revisión, destinos de tráfico ni
el marcador administrativo `alchify.co/configuration-batch` del servicio origen.

No crees primero una revisión sin configuración: el backend necesita la base,
los secretos y el bucket durante el arranque. Sobre la copia modifica solamente:

| Variable | Valor del nuevo cliente |
|---|---|
| `RESTAURANT_ID` | `$RestaurantId` |
| `RESTAURANT_ASSETS_BUCKET` | `$BucketName` |
| `TELEFONIA_PUBLIC_HOST` | host del nuevo servicio, sin `https://` |

Antes de conectar los canales, establecer explícitamente
`ORDERS_PICKUP_ENABLED=false` y `ORDERS_DELIVERY_ENABLED=false` en el servicio nuevo,
aunque estén activadas en el origen. Revisar el mínimo, revisión manual, avisos y
los seis SID; no copiar su carta o sus condiciones sin autorización. La configuración
de pedidos se aplica por entorno, sin overrides de BD. Su activación se hace al final.

El nombre efectivo se configura en `restaurantes.name`. Si existe la clave
adicional `RESTAURANT_NAME`, actualízala por coherencia, pero no sustituye al
nombre de PostgreSQL. Los teléfonos, remitentes, Content SID, transferencia
y documentos pueden conservarse provisionalmente cuando se pide una copia,
dejando su personalización para después. Copiar esos valores no mueve los
webhooks ni transfiere la propiedad de un número.

Conserva el usuario de base de datos `alchify`, los secretos compartidos y
`CORS_ALLOWED_ORIGINS=https://app.alchify.co`. Despliega y obtén su URL:

```powershell
$ServiceUrl = gcloud run services describe $ServiceName `
  --region=$Region `
  --format="value(status.url)"

$PublicHost = ([uri]$ServiceUrl).Host
```

Actualiza `TELEFONIA_PUBLIC_HOST` con `$PublicHost`, crea una revisión nueva y
comprueba:

```powershell
Invoke-RestMethod "$ServiceUrl/health/live"
Invoke-RestMethod "$ServiceUrl/health/ready"
```

`ready` debe responder correctamente antes de conectar Twilio y habilitar el
uso de la app. En el alta vacía puedes publicar previamente su enrutamiento en
Vercel, dejando claramente pendiente el acceso hasta la activación.

Compara el entorno final con el origen en memoria e imprime solo nombres de
claves faltantes o diferentes. Las diferencias iniciales deben estar limitadas
a identidad, bucket, host y cualquier personalización expresamente elegida.
No vuelques credenciales a logs ni a un manifiesto versionado. Contrasta las
claves con `alchify/environment-catalog.json`; la normalización habitual está
en `scripts/complete_cloud_run_environment.py` y conserva valores declarados,
pero retira claves obsoletas y opciones vacías locales/avanzadas. Ese script
rechaza referencias a secretos: no lo uses para aplanarlas.

### 6.1. Incorporar el servicio al ciclo de publicación

Antes de considerar el alta terminada, adapta
`.github/workflows/deploy-backend.yml`: añade el slug a las opciones de
`workflow_dispatch`, al caso individual y a la lista de `all`. Añade también
su asociación servicio → Job en **Keep economics Jobs on deployed backend
image**, y en `ECONOMICS_JOB_BY_SERVICE` de
`AlchifyAdministrador/src/server/cloud-run.ts`. Sin esos cambios, el servicio
nuevo no recibe la publicación habitual y el administrador no sincroniza su
Job económico. Actualiza `docs/build.md` con los nuevos destinos y ejecuta
las comprobaciones de los componentes que se modifiquen.

### 6.2. Conciliación económica

Crea un Job independiente `alchify-economics-reconcile-<slug>` en
`europe-southwest1`, con la imagen y las variables del servicio nuevo,
conexión Cloud SQL, una tarea, cero reintentos y timeout de 600 segundos.
El comando actual es `python scripts/reconcile_call_economics.py --limit 200`;
no copies el comando del Job de migraciones.

Los Jobs actuales usan `alchify-migrate@alchify.iam.gserviceaccount.com`.
Comprueba `roles/cloudsql.client` y `iam.serviceAccounts.actAs` de las
identidades de despliegue y del administrador sobre la cuenta elegida.
Cloud Scheduler está en **europe-west1**, no en la región del servicio.
Programa el Job diariamente en `Europe/Madrid`, por ejemplo a las 03:15
si ese turno sigue libre, con POST a
`https://run.googleapis.com/v2/projects/alchify/locations/europe-southwest1/jobs/JOB:run`
y OAuth de una cuenta con `roles/run.invoker` sobre el Job. Véase
[call-economics.md](../Restaurantes/RestaurantesBackend/docs/call-economics.md).

El workflow sincroniza imagen y entorno del Job y falla si falta un Job
registrado para un servicio seleccionado. El administrador necesita también
`run.jobs.get`, `run.jobs.update` y `iam.serviceAccounts.actAs` para sincronizarlo.
No ejecutes una reconciliación real como simple prueba local.

### 6.3. Despacho periódico de notificaciones

Es independiente del Job económico. Crear un Scheduler por restaurante para hacer
POST cada minuto a `$ServiceUrl/internal/v1/notificaciones/despachar`, con
cabecera `Authorization: Bearer <INTERNAL_DISPATCH_SECRET de ese servicio>`.
Usar `europe-west1` como región de Scheduler y `Europe/Madrid` como zona; la región
actual de Cloud Run no es una región válida de Scheduler. Comprobar las regiones
soportadas si cambia la infraestructura.

Revisar si ya existe una tarea para esa URL antes de crear otra. Configurar la
cabecera sensible desde una interfaz o herramienta que no la escriba en Git ni
la imprima en comandos/logs. Este endpoint usa su secreto interno, no el JWT del
personal ni el OAuth del Job económico. Verificar una ejecución y su HTTP correcto.
El envío inmediato posterior a una operación no sustituye esta recuperación.
Revisar las entregas antiguas pendientes o inciertas antes de arrancar un despacho
que pudiera enviar mensajes reales.

### 6.4. Activación de pedidos

En **Administrador → Configuración → Variables de entorno de Cloud Run**, elegir
el servicio por `RESTAURANT_ID`, actualizar desde Google Cloud y abrir **Pedidos**.
Son nueve variables `ORDERS_*` y seis Content SID; ver [catálogo](environment-catalog.md).

1. Confirmar carta habilitada, cocina y excepciones, contexto publicado y transportes.
2. Configurar `ORDERS_MIN_TOTAL_EUR` (común a ambas modalidades) y las dos revisiones
   manuales. La confirmación del cliente sigue siendo obligatoria en ambos casos.
3. Para mensajes de estado por WhatsApp, obtener plantillas Utility españolas
   aprobadas y configurar los SID y avisos correspondientes. El panel valida el
   formato, no la aprobación de Twilio. Para probar sin plantillas, desactivar los
   cuatro avisos de estado: el chatbot puede seguir conversando y registrar pedidos.
4. Activar solo las modalidades contratadas y usar **Guardar y desplegar**.
5. Comprobar nueva revisión, salud, entorno efectivo y sincronización del Job económico.
6. Probar llamadas y WhatsApp dentro de cocina, Avisos y sus acciones. Registrar
   como pendientes las comprobaciones con proveedores que no se hayan realizado.

No trasladar la precedencia BD/entorno de reservas a pedidos ni mantener el mínimo
manualmente en otro documento. No activar una modalidad antes de tener productos
válidos o prometer mensajes que estén apagados.

## 7. Configurar Twilio

En el número asignado al cliente configura:

```text
Voice webhook: https://HOST-DEL-NUEVO-SERVICIO/voice
WhatsApp incoming message: https://HOST-DEL-NUEVO-SERVICIO/whatsapp/reply
Método: POST
```

Comprueba que el número no siga apuntando a otro servicio. Haz una llamada y
verifica el saludo, el nombre del restaurante y sus ubicaciones.

Este paso puede posponerse en una copia provisional. Conserva los webhooks de
Alchi Burger y personaliza después remitentes, transferencia y plantillas desde
**Configuración → Variables de entorno de Cloud Run**. Revisa `TWILIO_VALIDATE_SIGNATURES` con
el host definitivo: el código permite desactivarlo expresamente; no asumas
que `/health/ready` garantiza que esté activado.

## 8. Añadir el enrutamiento a la aplicación

La contraseña nunca se añade a Vercel. Solo se registra la asociación pública
entre usuario y backend.

Añade también el cliente a `builtInRestaurants` en
`AlchifyAplicacion/Web/src/config/restaurants.ts` si debe estar disponible en
compilaciones que no definan `EXPO_PUBLIC_RESTAURANTS_JSON`, incluidas las
nativas. La variable pública sustituye esa lista cuando contiene JSON válido;
no combina automáticamente ambas listas.

Desde `AlchifyAplicacion/Web`, recupera el JSON actual desde la configuración
del proyecto o reconstruye la lista completa incluyendo todos los restaurantes.
Cada elemento debe tener este formato:

```json
{
  "id": "nuevo-restaurante",
  "username": "nuevo-restaurante",
  "name": "Nuevo Restaurante",
  "location": "Ciudad",
  "apiUrl": "https://URL-REAL-DEL-SERVICIO"
}
```

En PowerShell, añade el elemento a la lista completa y genera JSON válido:

```powershell
$Restaurants = @(
  [PSCustomObject]@{
    id = "alchi-burger"
    username = "alchiburger"
    name = "Alchi Burger"
    apiUrl = "https://alchify-alchi-burger-os6f3lu2qa-no.a.run.app"
  },
  [PSCustomObject]@{
    id = "caprichos-oviedo"
    username = "caprichos-oviedo"
    name = "Caprichos"
    location = "Oviedo"
    apiUrl = "https://alchify-caprichos-oviedo-os6f3lu2qa-no.a.run.app"
  },
  [PSCustomObject]@{
    id = "caprichos-salinas"
    username = "caprichos-salinas"
    name = "Caprichos"
    location = "Salinas"
    apiUrl = "https://alchify-caprichos-salinas-os6f3lu2qa-no.a.run.app"
  },
  [PSCustomObject]@{
    id = "la-chalana"
    username = "chalana"
    name = "La Chalana"
    apiUrl = "https://alchify-la-chalana-os6f3lu2qa-no.a.run.app"
  },
  [PSCustomObject]@{
    id = "artesa-ferrol"
    username = "artesa-ferrol"
    name = "Artesa Ferrol"
    location = "Ferrol"
    apiUrl = "https://alchify-artesa-ferrol-os6f3lu2qa-no.a.run.app"
  },
  [PSCustomObject]@{
    id = $RestaurantId
    username = $AppUsername
    name = $RestaurantName
    location = "Ciudad"
    apiUrl = $ServiceUrl
  }
)

$RestaurantsJson = $Restaurants | ConvertTo-Json -Compress

npx vercel env add EXPO_PUBLIC_RESTAURANTS_JSON production `
  --value "$RestaurantsJson" `
  --no-sensitive `
  --visibility=config `
  --force `
  --yes

# Publicar después mediante la integración Git descrita en docs/build.md.
# vercel --prod se reserva para una publicación manual expresamente solicitada.
```

La lista del ejemplo debe ampliarse con todos los clientes existentes; no se
deben eliminar las entradas anteriores. El cambio de la variable requiere un
nuevo despliegue porque Expo incorpora la configuración durante la compilación.

## 9. Validación final

Realiza estas comprobaciones:

1. El login solo muestra usuario y contraseña.
2. `$AppUsername` y su contraseña permiten entrar.
3. La cuenta muestra el nombre y la sede correctos.
4. Agenda, ubicaciones y mesas pertenecen únicamente al nuevo restaurante.
5. Crear, editar y cancelar una reserva funciona.
6. Las notificaciones no contienen datos de otro restaurante.
7. El número Twilio reproduce el saludo correcto y usa el contexto del cliente.
8. Un usuario o contraseña incorrectos devuelve el mensaje genérico de acceso.
9. El administrador resuelve un único servicio por `RESTAURANT_ID` y puede
   gestionar sus documentos y crear una revisión sin alterar otros tenants.
10. Servicio y Job económico tienen la misma imagen y entorno; Scheduler
    económico apunta al Job nuevo y el workflow contempla el destino individual y `all`.
11. Hay despacho de notificaciones cada minuto, con secreto del servicio y ejecución correcta.
12. Si se ofrecen pedidos: productos/precios/indicadores, mínimo, confirmación del
    cliente, revisión del restaurante, total verbalizado, duplicados y estados finales
    correctos en llamada y WhatsApp. La bandeja no acciona snapshots históricos.
13. La app web incorpora el restaurante; las compilaciones nativas usadas también
    deben actualizarse. No confundir una publicación Vercel con una APK nueva.

Si se han pospuesto la app o Twilio, registra esas comprobaciones como
pendientes; un servicio listo no equivale a un canal o login ya habilitado.

## 10. Cambios posteriores

- Contraseña: preferir el cambio desde Cuenta; invalida sesiones según el contrato
  de autenticación. Una reparación SQL debe conservar esas garantías y auditoría.
- Mesas y ubicaciones: usar la app o el administrador con el tenant correcto.
- Carta: Ajustes → Carta; cambiar un producto no altera las líneas históricas.
- Pedidos: sus políticas se cambian en el grupo Pedidos y requieren revisión nueva.
  Desactivar una modalidad no bloquea los pedidos ya registrados.
- Documentos: usa la app o el administrador, que actualizan objeto y
  manifiesto/checksum; las conversaciones nuevas refrescan el contexto sin
  reiniciar. Para una sustitución manual, sincroniza también el checksum.
- Prompt, instrucciones o WAV: sincroniza objeto y manifiesto y usa el flujo
  **Guardar y desplegar** del administrador para recargar con una revisión.
- Voz, saludo y transferencia: se gestionan desde **Configuración → Variables de entorno de Cloud Run**; las columnas históricas `assistant_*` ya no gobiernan
  el runtime y el endpoint de edición desde la app se ha retirado.
- Nombre de usuario: actualiza tanto `app_users.username` como `username` en
  `EXPO_PUBLIC_RESTAURANTS_JSON` y vuelve a desplegar Vercel.
- Imagen backend: despliega el mismo digest nuevo en todos los servicios que
  deban recibir la actualización.

Como referencia de una incorporación real con dos sedes, consulta
`docs/despliegue_caprichos.md`.

El caso de la demo de Ronda 14, con su secuencia de alta, validaciones,
incidencias y aprendizajes para el siguiente cliente, está en
`docs/implantacion-ronda14.md`. Incluye también la baja efectiva del tenant,
para tener ambos extremos del ciclo de vida como referencia.
