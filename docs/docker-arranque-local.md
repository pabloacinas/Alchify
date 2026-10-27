# Arranque local de restaurantes

Desde `Restaurantes/RestaurantesBackend`. Usa `compose.yaml`, una base de desarrollo
y recursos propios; no apuntes a producción. Para clínicas el Compose y las
instrucciones están en [su backend](../Clinicas/ClinicasBackend/README.md).

## Preparación inicial

1. Iniciar Docker Desktop y comprobar `docker info`.
2. Copiar `.env.example` a `.env` si todavía no existe y revisar sus valores.
   No sobrescribir un archivo privado ya preparado ni subirlo a Git.
3. Preparar los recursos del restaurante en el directorio que se montará como
   `/app/restaurant-assets`. El default es `./alchify-alchi-burger-assets`, no
   una carta o un prompt incorporados automáticamente en la imagen. El override
   del host es `RESTAURANT_ASSETS_DIR_HOST`.
4. Crear un manifiesto propio a partir de
   `scripts/restaurant.manifest.example.json`, con rutas que existan de verdad.
   Para saludo dinámico, `SALUDO_GRABACION=true`; no se exige WAV. Para saludo
   grabado, registrar y preparar el WAV. No inventar datos de un restaurante real.

## Base, esquema, configuración y usuario

```powershell
docker compose up -d postgres migrate
```

`migrate` ejecuta **solo `alembic upgrade head`**. No sincroniza mesas, horarios o
recursos, no importa carta y no crea usuarios. Una salida `exited (0)` es normal.
El volumen `postgres_data` conserva los datos entre reinicios.

Para aplicar el manifiesto y el seed explícitos desde el host:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
$env:DATABASE_URL = 'postgresql+psycopg://alchify:alchify_local@127.0.0.1:5432/alchify'
$env:RESTAURANT_ID = 'mi-restaurante'
# Preparar antes mi-restaurante.manifest.json y los INITIAL_APP_* privados.
python scripts/bootstrap_restaurant.py mi-restaurante.manifest.json
python -m alchify.database.seed
```

El puerto, usuario y contraseña anteriores son los defaults **locales** de Compose;
adaptarlos si se han cambiado. El `RESTAURANT_ID` del manifiesto, seed y backend
ha de coincidir. Los `INITIAL_APP_*` son del seed del host; escribirlos en `.env`
no implica que el contenedor `migrate` los consuma. El seed puede crear ejemplos
comerciales ausentes en tenants de demo. No usar credenciales de ejemplo en público.
Reaplicar el bootstrap sustituye colecciones de configuración: revisar antes
si se han editado desde las interfaces.

## Arrancar y comprobar

```powershell
docker compose up -d --build backend
docker compose ps
Invoke-RestMethod http://localhost:8080/health/live
Invoke-RestMethod http://localhost:8080/health/ready
```

El backend espera PostgreSQL y que `migrate` termine. Readiness verifica el head
y la configuración; un 200 de liveness no garantiza recursos, tenant o canales.
Si falla, consultar logs y corregir datos/rutas en lugar de crear tablas a mano.
Las variables del host no se pasan todas al contenedor: comprobar `environment`
y los volúmenes de `compose.yaml`.

## Pedidos en desarrollo

El Compose actual no enumera las nuevas `ORDERS_*`. Para probar en Docker,
crear un `compose.override.yaml` local ignorado, además de carta estructurada:

```yaml
services:
  backend:
    environment:
      ORDERS_PICKUP_ENABLED: "true"
      ORDERS_DELIVERY_ENABLED: "true"
      ORDERS_MIN_TOTAL_EUR: "20"
      ORDERS_PICKUP_REQUIRE_CONFIRMATION: "true"
      ORDERS_DELIVERY_REQUIRE_CONFIRMATION: "true"
      ORDERS_PICKUP_DECISION_MESSAGE_ENABLED: "false"
      ORDERS_DELIVERY_DECISION_MESSAGE_ENABLED: "false"
      ORDERS_PICKUP_READY_MESSAGE_ENABLED: "false"
      ORDERS_DELIVERY_DISPATCHED_MESSAGE_ENABLED: "false"
```

Es un ejemplo de entorno local: no activa datos en producción ni sustituye el
catálogo. Sin transportes preparados, mantener `MESSAGE_CHANNEL=none` y no iniciar
sesiones reales. Con Python fuera de Docker, las variables se leen directamente
del entorno/archivo local. Los documentos no generan productos en BD.

## Reinicio, logs y aplicación

```powershell
docker compose logs --tail=100 backend
docker compose stop
# Para volver a levantar sin borrar datos:
docker compose up -d
```

No usar `down -v` como reinicio: elimina la base del volumen. Requiere intención
expresa de borrar el entorno local. Tras cambiar código o variables incorporadas,
reconstruir/recrear el servicio; no basta con reiniciar el proceso anterior.

La [aplicación del personal](../AlchifyAplicacion/README.md) se inicia en otra
terminal desde `AlchifyAplicacion/Web` con `npm install` y `npm run web`.
`EXPO_PUBLIC_API_URL=http://localhost:8080` cambia la entrada incorporada de
Alchi Burger; un tenant local con otro usuario necesita su entrada en la lista
`EXPO_PUBLIC_RESTAURANTS_JSON`.

## Pruebas y despacho

Las pruebas destructivas requieren **otra base** con `test`/`pytest` en el nombre;
ver [pruebas.md](pruebas.md). Nunca utilizar la URL de producción ni esta base de
trabajo con datos que se deban conservar. La instancia de PostgreSQL puede ser
local/Docker, pero la base de test debe ser explícita.

El dispatcher no es un servicio Compose. Puede invocarse de forma controlada
con POST a `/internal/v1/notificaciones/despachar` y bearer
`INTERNAL_DISPATCH_SECRET`; puede producir envíos si los transportes están
habilitados. Los tests unitarios los simulan. En producción se programa por
restaurante cada minuto, separado del Scheduler económico diario.
