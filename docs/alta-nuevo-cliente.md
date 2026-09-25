# Alta de un nuevo cliente

Este tutorial describe cómo incorporar un restaurante nuevo reutilizando la
misma base PostgreSQL, la misma imagen Docker y la misma aplicación Alchify.
Cada restaurante tiene:

- un registro propio en `restaurantes`;
- ubicaciones, mesas, horarios, recursos y un único usuario compartido en
  `app_users`;
- un bucket de Cloud Storage;
- un servicio independiente de Cloud Run;
- un número de Twilio y sus webhooks;
- una entrada de enrutamiento en la aplicación desplegada en Vercel.

Para un restaurante integrado con CoverManager, configura además
`ALCHIFY_MODE=integrated`, `INTEGRATED_PROVIDER=covermanager`, el transporte,
el slug y la clave. CoverManager gestiona agenda, zonas, disponibilidad y
comprobantes; la app de personal oculta agenda y mesas. El registro del
restaurante, su usuario y los recursos conversacionales siguen siendo
obligatorios, pero el inventario local no decide la disponibilidad.

No se crea un usuario PostgreSQL por cliente. Todos los servicios usan por
ahora el usuario PostgreSQL administrativo `alchify`. El usuario de los
camareros pertenece a `app_users` y es distinto del usuario de PostgreSQL.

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
│   └── horario.md
└── audio/                         # solo para saludo pregrabado
    └── greeting.wav
```

Solo los restaurantes con `SALUDO_GRABACION=false` necesitan
`audio/greeting.wav` o sus variantes por voz. Con saludo dinámico no se declara
el recurso `greeting_audio` ni se suben WAV.

Revisa antes de continuar:

- que el prompt solo use placeholders admitidos por el backend;
- que los documentos se abran correctamente;
- que el horario de reservas también esté estructurado en la base de datos;
- si se usa saludo pregrabado, que `greeting.wav` sea válido y definitivo.

## 3. Crear el bucket y subir los archivos

Desde `AlchifyBackend`:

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

Sube únicamente las rutas utilizadas por el restaurante:

```powershell
gcloud storage rsync ".\alchify-nuevo-restaurante-assets\prompts" "gs://$BucketName/prompts" --recursive
gcloud storage rsync ".\alchify-nuevo-restaurante-assets\instructions" "gs://$BucketName/instructions" --recursive
gcloud storage rsync ".\alchify-nuevo-restaurante-assets\context" "gs://$BucketName/context" --recursive
gcloud storage cp ".\alchify-nuevo-restaurante-assets\audio\greeting.wav" "gs://$BucketName/audio/greeting.wav"
```

## 4. Dar de alta los datos

No es necesario ejecutar Alembic para incorporar un restaurante si la base ya
está en la última revisión. Alembic solo se ejecuta cuando cambia el esquema.

Usa como plantilla:

- `scripts/restaurant.manifest.example.json` para conocer todos los campos;
- `scripts/caprichos_onboarding.sql` como ejemplo de SQL transaccional e
  idempotente.

El SQL nuevo debe incluir, como mínimo:

1. `restaurantes` con `id=$RestaurantId`;
2. `ubicaciones` y `mesas` con el mismo `restaurant_id`;
3. periodos `opening` y `kitchen` en `restaurant_schedule_periods`;
4. los objetos del bucket en `restaurant_resources`;
5. una fila en `app_users` con `username=$AppUsername`.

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

## 5. Reutilizar la imagen del backend

Obtén el digest que ya está funcionando en Alchi Burger:

```powershell
$ExistingService = "alchify-backend"

$LatestRevision = gcloud run services describe $ExistingService `
  --region=$Region `
  --format="value(status.latestReadyRevisionName)"

$RuntimeImage = gcloud run revisions describe $LatestRevision `
  --region=$Region `
  --format="value(spec.containers[0].image)"

$RuntimeImage
```

El nuevo servicio debe usar exactamente ese digest. No se construye una imagen
específica para el cliente.

## 6. Crear el servicio Cloud Run

En Google Cloud Console abre Cloud Run y crea un servicio nuevo. Durante la
creación, antes de desplegar la primera revisión:

1. usa `$ServiceName` como nombre y `europe-southwest1` como región;
2. selecciona `$RuntimeImage` como imagen;
3. permite el acceso no autenticado;
4. configura la cuenta de servicio `alchify-runtime`;
5. añade la conexión Cloud SQL
   `alchify:europe-southwest1:alchify-database`;
6. copia todas las variables y referencias a secretos de `alchify-backend` o
   de otro restaurante que ya funcione;
7. configura 1 CPU, 1 GiB, concurrencia 4, mínimo 0 y máximo 1 instancia.

No crees primero una revisión sin configuración: el backend necesita la base,
los secretos y el bucket durante el arranque. Sobre la copia modifica solamente:

| Variable | Valor del nuevo cliente |
|---|---|
| `RESTAURANT_ID` | `$RestaurantId` |
| `RESTAURANT_ASSETS_BUCKET` | `$BucketName` |
| `TWILIO_SMS_FROM_NUMBER` | número Twilio del cliente en formato E.164 |
| `TWILIO_TRANSFER_PHONE_NUMBER` | teléfono real del restaurante |
| `TELEFONIA_PUBLIC_HOST` | host del nuevo servicio, sin `https://` |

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

`ready` debe responder correctamente antes de configurar Twilio o Vercel.

## 7. Configurar Twilio

En el número asignado al cliente configura:

```text
Voice webhook: https://HOST-DEL-NUEVO-SERVICIO/voice
Método: POST
```

Comprueba que el número no siga apuntando a otro servicio. Haz una llamada y
verifica el saludo, el nombre del restaurante y sus ubicaciones.

## 8. Añadir el enrutamiento a la aplicación

La contraseña nunca se añade a Vercel. Solo se registra la asociación pública
entre usuario y backend.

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
    apiUrl = "https://api.alchify.co"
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

npx vercel --prod --yes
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

## 10. Cambios posteriores

- Contraseña: genera un hash nuevo y actualiza `app_users.password_hash`.
- Mesas y ubicaciones: actualiza la base de datos con `restaurant_id` correcto.
- Prompt, documentos o WAV: sustituye los objetos del bucket y crea una nueva
  revisión de Cloud Run para recargar la configuración.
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
