# Plan de migración de SQLite a PostgreSQL y dockerización de Restaurantes/RestaurantesBackend

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

## 1. Objetivo

Migrar `Restaurantes/RestaurantesBackend` desde SQLite a PostgreSQL, ejecutar PostgreSQL localmente con Docker Compose y producir una imagen Docker del backend apta para desplegarse posteriormente en Google Cloud Run.

Al terminar este plan deben cumplirse simultáneamente estas condiciones:

- SQLite ha desaparecido por completo del código, la configuración, los tests y la documentación activa.
- No se migran ni se conservan reservas ni otros datos de la base SQLite existente.
- Una instalación limpia puede crear el esquema PostgreSQL mediante Alembic y cargar la configuración física del restaurante.
- Crear, consultar, modificar y cancelar reservas funciona contra PostgreSQL.
- Dos procesos concurrentes no pueden reservar una misma mesa en periodos solapados.
- El backend y PostgreSQL pueden arrancarse localmente con Docker Compose.
- La imagen de producción arranca sin herramientas de desarrollo y escucha el puerto indicado por `PORT`.
- El contenedor no contiene secretos ni bases de datos locales y se ejecuta como usuario no root.
- Toda la batería de tests y las verificaciones Docker descritas en este documento pasan realmente.

Este documento está pensado para ser ejecutado de forma secuencial por Antigravity con Gemini 3.1 Pro. No se debe avanzar de hito si sus verificaciones obligatorias no pasan.

---

## 2. Decisiones técnicas cerradas

Estas decisiones forman parte del alcance y no deben reabrirse durante la implementación salvo impedimento técnico demostrado:

1. **Motor:** PostgreSQL. No se mantiene un modo alternativo SQLite.
2. **Persistencia Python:** SQLAlchemy 2.x con `psycopg` 3.
3. **Migraciones:** Alembic. La aplicación no crea ni altera tablas al arrancar.
4. **Desarrollo local:** Docker Compose con un servicio PostgreSQL y volumen persistente.
5. **Producción:** una única imagen del backend, compatible con Cloud Run y configurable íntegramente mediante variables de entorno.
6. **Región futura:** Cloud Run y Cloud SQL estarán en la misma región, previsiblemente `europe-southwest1`. Este plan no crea recursos cloud.
7. **Fechas:** los instantes se almacenan como `TIMESTAMPTZ` en UTC. La conversión de entrada y salida usa `Europe/Madrid`, configurable mediante `RESTAURANT_TIMEZONE`.
8. **Concurrencia:** PostgreSQL es la autoridad final. Se usarán transacciones, bloqueos de filas y una restricción de exclusión GiST que impida solapamientos por mesa.
9. **Códigos:** el código de confirmación pasa a seis dígitos, se genera con `secrets`, tiene restricción única y se reintenta en caso de colisión.
10. **Compatibilidad funcional:** se conservan los contratos públicos utilizados por la máquina conversacional siempre que sea razonable. La capa de persistencia puede seguir devolviendo diccionarios con `fecha` y `hora` para reducir cambios fuera del repositorio.
11. **Migración de datos:** no habrá script SQLite → PostgreSQL, lectura dual, feature flag ni copia de reservas antiguas.
12. **Migraciones en producción:** no se ejecuta `alembic upgrade head` desde cada réplica web. Se ejecutará como paso único anterior al despliegue o mediante un futuro Cloud Run Job.

---

## 3. Arquitectura final esperada

```text
Twilio / cliente
       |
       v
FastAPI + Gemini Live
       |
       v
ServicioReservasReal
       |
       v
Repositorio PostgreSQL / SQLAlchemy
       |
       v
PostgreSQL
  |- ubicaciones
  |- mesas
  |- reservas
  `- reservas_mesas (bloqueos temporales protegidos por EXCLUDE)
```

Estructura orientativa:

```text
Restaurantes/RestaurantesBackend/
|- alembic.ini
|- compose.yaml
|- Dockerfile
|- .dockerignore
|- .env.example
|- requirements.txt
|- requirements-dev.txt              # si se decide separar dependencias
|- alembic/
|  |- env.py
|  `- versions/
|     `- 0001_initial_postgresql.py
|- alchify/
|  |- config.py
|  |- database/
|  |  |- __init__.py
|  |  |- engine.py
|  |  |- models.py
|  |  `- repository.py
|  `- ...
|- restaurant/
|  `- config.py
`- tests/
   |- conftest.py
   `- ...
```

Los nombres concretos pueden variar ligeramente, pero deben mantenerse separados:

- configuración de conexión;
- modelos/esquema;
- gestión del engine y sesiones;
- operaciones de reservas;
- migraciones.

No crear factories, interfaces o capas genéricas que no tengan más de una implementación real.

---

## 4. Contrato de configuración

Variables mínimas:

```dotenv
DATABASE_URL=postgresql+psycopg://alchify:alchify_local@postgres:5432/alchify
RESTAURANT_TIMEZONE=Europe/Madrid
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=2
DB_POOL_TIMEOUT=10
DB_POOL_RECYCLE=1800
PORT=8080
```

Reglas:

- `DATABASE_URL` es obligatoria fuera de tests unitarios que no usen persistencia.
- No incorporar contraseña predeterminada para producción.
- `.env.example` solo contiene valores locales no sensibles.
- `.env`, `private_secrets.py`, credenciales de Google y certificados deben quedar fuera de Git y del contexto Docker.
- Los enteros de pool deben validarse al cargar configuración y fallar con un mensaje claro si son inválidos.
- En tests de integración se inyectará una URL PostgreSQL separada; nunca se permitirá apuntar accidentalmente a una base cuyo nombre no indique que es de pruebas.

---

# Hito 0 — Baseline y protección del trabajo existente

## Objetivo

Registrar el estado real antes de modificar persistencia y distinguir fallos previos de regresiones.

## Tareas

- [x] Revisar `git status --short` y no sobrescribir cambios ajenos.
- [x] Registrar versión de Python, Docker y Docker Compose.
- [x] Ejecutar la suite local actual y guardar un resumen de tests aprobados, fallidos y omitidos.
- [x] Identificar pruebas que requieren credenciales o red y mantenerlas como opt-in.
- [x] Inventariar todos los imports y usos de `sqlite3`, `DB_SQLITE_PATH`, `SCHEMA_SQL_PATH`, `schema.sql`, `_get_connection` y SQL con placeholders `?`.
- [x] Inventariar todas las llamadas públicas realizadas a `DBManager` para conservar el comportamiento necesario.
- [x] Confirmar que los archivos de SQLite runtime no están versionados.
- [x] No hacer copia de seguridad de la base SQLite: el usuario ha autorizado descartarla.

## Verificaciones obligatorias

```powershell
git status --short
python --version
docker version
docker compose version
rg -n "sqlite3|DB_SQLITE_PATH|SCHEMA_SQL_PATH|schema.sql|_get_connection" Restaurantes/RestaurantesBackend
```

- [x] El resultado del baseline queda registrado al final de este documento o en `Restaurantes/RestaurantesBackend/tests/postgresql_migration_validation.md`.
- [x] Ningún fallo preexistente se etiqueta posteriormente como éxito.

---

# Hito 1 — PostgreSQL local reproducible

## Objetivo

Disponer de un PostgreSQL local aislado antes de tocar la lógica de reservas.

## Tareas

- [x] Crear `Restaurantes/RestaurantesBackend/compose.yaml`.
- [x] Añadir servicio `postgres` basado en una versión fija soportada de PostgreSQL, sin usar `latest`.
- [x] Configurar base, usuario y contraseña exclusivamente locales.
- [x] Publicar `5432` para permitir ejecutar Python desde el host.
- [x] Añadir volumen nombrado para desarrollo.
- [x] Añadir `healthcheck` con `pg_isready`.
- [x] Añadir servicio o comando explícito `migrate` para ejecutar `alembic upgrade head` una sola vez.
- [x] Crear `.env.example` y documentar la diferencia entre hostname `localhost` desde el host y `postgres` desde Compose.
- [x] Añadir comandos para borrar únicamente el volumen de desarrollo cuando se quiera probar una instalación limpia.

## Requisitos de seguridad

- La contraseña local puede ser conocida, pero debe estar marcada como no válida para producción.
- PostgreSQL no debe exponerse en la imagen del backend.
- No introducir secretos reales en Compose.

## Verificaciones obligatorias

```powershell
Set-Location Restaurantes/RestaurantesBackend
docker compose config
docker compose up -d postgres
docker compose ps
docker compose exec postgres pg_isready -U alchify -d alchify
```

- [x] `docker compose config` no muestra errores.
- [x] PostgreSQL llega a estado healthy.
- [x] Es posible abrir una conexión desde el host con la URL documentada.
- [x] Detener y volver a arrancar conserva los datos del volumen.

---

# Hito 2 — Dependencias y configuración de conexión

## Objetivo

Introducir SQLAlchemy, psycopg y Alembic sin cambiar todavía el comportamiento de negocio.

## Tareas

- [x] Añadir versiones acotadas compatibles de `SQLAlchemy`, `psycopg[binary]` y `alembic`.
- [x] Añadir `pytest` y cualquier plugin de tests exclusivamente a las dependencias de desarrollo.
- [x] Decidir y documentar qué dependencias son necesarias en producción y cuáles solo para audio local, generación de recursos o tests.
- [x] Si se separan requirements, garantizar que `requirements.txt` representa la imagen de producción y `requirements-dev.txt` extiende las herramientas locales.
- [x] Sustituir `DB_SQLITE_PATH` y `SCHEMA_SQL_PATH` por el contrato de variables de la sección 4.
- [x] Crear un único `Engine` por proceso con `pool_pre_ping=True`.
- [x] Configurar `pool_size`, `max_overflow`, `pool_timeout` y `pool_recycle` desde entorno.
- [x] Crear una factoría de sesiones/transacciones con context manager y rollback garantizado.
- [x] Añadir `dispose()` para el cierre ordenado del proceso.
- [x] Evitar conexiones globales por hilo y evitar mantener una sesión abierta durante toda una llamada.
- [x] Configurar Alembic para tomar `DATABASE_URL` del mismo origen, sin grabar credenciales en `alembic.ini`.

## Verificaciones obligatorias

- [x] Una prueba abre una sesión, ejecuta `SELECT 1`, la devuelve al pool y cierra el engine.
- [x] Una excepción dentro del context manager produce rollback.
- [x] Importar configuración sin `DATABASE_URL` genera un error explícito solo cuando se necesita acceso a base de datos, no al ejecutar utilidades totalmente independientes.
- [x] No queda ninguna contraseña real en el diff.

---

# Hito 3 — Esquema PostgreSQL inicial mediante Alembic

## Objetivo

Crear un esquema nuevo, íntegro y nativo de PostgreSQL. No traducir mecánicamente `schema.sql`.

## Modelo obligatorio

### `ubicaciones`

- `id TEXT PRIMARY KEY`
- `nombre TEXT NOT NULL UNIQUE`

### `mesas`

- `id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY`
- `ubicacion_id TEXT NOT NULL REFERENCES ubicaciones(id)`
- `capacidad INTEGER NOT NULL CHECK (capacidad > 0)`
- `activa BOOLEAN NOT NULL DEFAULT TRUE`
- índice por `(ubicacion_id, activa)`

### `reservas`

- `id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY`
- `ubicacion_id TEXT NOT NULL REFERENCES ubicaciones(id)`
- `inicio TIMESTAMPTZ NOT NULL`
- `fin TIMESTAMPTZ NOT NULL`
- `personas INTEGER NOT NULL CHECK (personas > 0)`
- `nombre TEXT NOT NULL`
- `telefono TEXT NOT NULL`
- `telefono_normalizado TEXT NOT NULL`
- `estado TEXT NOT NULL DEFAULT 'confirmada'`
- `codigo_confirmacion TEXT NOT NULL UNIQUE`
- `creado_en TIMESTAMPTZ NOT NULL DEFAULT now()`
- `actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now()`
- `CHECK (fin > inicio)`
- `CHECK (estado IN ('confirmada', 'cancelada'))`
- índices para código y para las búsquedas por `(telefono_normalizado, estado, inicio)`, `(estado, inicio)` y nombre

### `reservas_mesas`

- `reserva_id BIGINT NOT NULL REFERENCES reservas(id) ON DELETE CASCADE`
- `mesa_id BIGINT NOT NULL REFERENCES mesas(id)`
- `inicio TIMESTAMPTZ NOT NULL`
- `fin TIMESTAMPTZ NOT NULL`
- clave primaria `(reserva_id, mesa_id)`
- `CHECK (fin > inicio)`
- columna rango generada `periodo TSTZRANGE` con límites `[)` o expresión equivalente en la restricción
- extensión `btree_gist`
- restricción `EXCLUDE USING gist (mesa_id WITH =, periodo WITH &&)`

Los límites `[)` son obligatorios: una reserva que termina exactamente a las 22:00 no bloquea otra que empieza a las 22:00.

## Configuración física inicial

La distribución de mesas es configuración del restaurante, no datos históricos. Debe existir una fuente de verdad versionada en `restaurant/config.py`, por ejemplo `TABLES`, con IDs estables, capacidad y ubicación.

Como configuración inicial de Alchi Burger se puede expresar explícitamente el inventario funcional actual:

- Comedor (`1`): cinco mesas de 4 y cinco mesas de 2.
- Terraza (`2`): cinco mesas de 4.

No se debe leer este inventario desde SQLite durante instalación o migración.

## Tareas

- [x] Crear modelos SQLAlchemy y metadata.
- [x] Crear migración Alembic `0001_initial_postgresql` revisada manualmente.
- [x] Activar `btree_gist` en la migración.
- [x] Crear todas las restricciones explícitamente; no confiar solo en validaciones Python.
- [x] Añadir carga idempotente de ubicaciones y mesas desde configuración versionada.
- [x] No ejecutar seed destructivo en cada arranque.
- [x] Definir una estrategia explícita para cambios futuros del inventario de mesas mediante nuevas migraciones o comando administrativo.
- [x] Eliminar `alchify/database/schema.sql` cuando la migración equivalente exista y esté comprobada.
- [x] No proporcionar migración de datos desde SQLite.

## Verificaciones obligatorias

Partiendo de una base vacía:

```powershell
docker compose run --rm migrate
docker compose exec postgres psql -U alchify -d alchify -c "\dt"
docker compose exec postgres psql -U alchify -d alchify -c "SELECT id, capacidad, ubicacion_id FROM mesas ORDER BY id;"
```

- [x] `alembic current` coincide con `alembic heads`.
- [x] Repetir `alembic upgrade head` es seguro.
- [x] Las dos ubicaciones y las quince mesas esperadas existen exactamente una vez.
- [x] Insertar personas `0`, capacidad `0`, estado inválido o un intervalo invertido falla en PostgreSQL.
- [x] Insertar dos asignaciones solapadas para una misma mesa falla por restricción.
- [x] Insertar reservas contiguas, por ejemplo 21:00–22:00 y 22:00–23:00, sí funciona.

---

# Hito 4 — Repositorio PostgreSQL y operaciones atómicas

## Objetivo

Reemplazar `DBManager` por una implementación PostgreSQL cuya corrección no dependa de locks en memoria.

## API funcional a cubrir

- encontrar combinación de mesas disponibles;
- buscar huecos alternativos;
- crear reserva confirmada;
- obtener reserva por código;
- obtener reservas por nombre;
- obtener reserva activa por teléfono;
- cancelar reserva;
- modificar reserva confirmada.

## Reglas transaccionales obligatorias

### Creación

Una creación debe ejecutarse en una sola transacción:

1. Convertir fecha y hora del restaurante a datetimes conscientes de zona y después a UTC.
2. Bloquear con `SELECT ... FOR UPDATE`, en orden de ID, las mesas activas de la ubicación candidata.
3. Consultar ocupación de nuevo después de adquirir el bloqueo.
4. Calcular la combinación óptima: menor exceso de capacidad y, en empate, menor número de mesas.
5. Insertar `reservas` y `reservas_mesas`.
6. Confirmar la transacción.
7. Tratar una violación de exclusión como pérdida de carrera, no como error genérico. Recalcular o devolver `sin_disponibilidad` de forma controlada.

El `threading.Lock` debe desaparecer. La restricción `EXCLUDE` constituye la última defensa incluso si una ruta futura olvida bloquear.

### Modificación

Una modificación debe:

1. bloquear la reserva con `SELECT ... FOR UPDATE`;
2. verificar que sigue confirmada;
3. bloquear mesas candidatas en orden determinista;
4. calcular disponibilidad excluyendo las asignaciones de la propia reserva;
5. actualizar reserva y asignaciones en una sola transacción;
6. conservar completamente la reserva anterior si cualquier paso falla.

Nunca borrar primero las mesas antiguas y hacer commit antes de asegurar las nuevas.

### Cancelación

La cancelación debe ser atómica e idempotente:

- actualizar solo una reserva confirmada;
- eliminar sus asignaciones en la misma transacción;
- repetir la cancelación no debe producir una excepción ni reactivar nada;
- devolver un resultado que diferencie `cancelada`, `ya_cancelada` y `no_encontrada` si el servicio necesita comunicarlo.

### Códigos

- Generar seis dígitos.
- Actualizar extractores, prompts, documentación, WhatsApp/SMS y tests que presupongan cuatro dígitos.
- Ante `UniqueViolation`, generar otro código y reintentar un número pequeño y acotado de veces.
- No convertir cualquier error de base de datos en “sin disponibilidad”.

### Teléfonos

- Centralizar normalización a un formato canónico.
- Guardar original y normalizado.
- Consultar por `telefono_normalizado` en SQL usando índice.
- Eliminar el patrón actual de cargar todas las reservas y recorrerlas en Python.

### Excepciones y logs

- Sustituir `print` de errores de base de datos por logging estructurado.
- No incluir nombres, teléfonos, contraseñas ni URLs completas de base de datos en logs.
- Las excepciones inesperadas deben conservar su causa para observabilidad, pero la respuesta al usuario debe seguir siendo controlada.

## Verificaciones obligatorias

- [x] CRUD completo contra PostgreSQL real.
- [x] Rollback comprobado al provocar fallo tras insertar `reservas` pero antes de completar `reservas_mesas`.
- [x] Una modificación fallida deja intacta la reserva y sus mesas anteriores.
- [x] La búsqueda por teléfono se resuelve con una consulta indexable.
- [x] La duración configurada de una hora se refleja exactamente en inicio y fin.
- [x] Todos los datetimes internos son conscientes de zona; no se compara `datetime.now()` naive con datos de PostgreSQL.

---

# Hito 5 — Integración con conversación, Live y webhooks

## Objetivo

Conectar el repositorio nuevo sin romper los tres caminos de acceso a reservas.

## Caminos que deben probarse

1. Máquina conversacional clásica en `reservations/manager.py`.
2. Herramientas de Gemini Live en `voice/live/tools.py`.
3. Consulta/cancelación desde webhook de WhatsApp en `telephony/server.py`.

## Tareas

- [x] Sustituir construcción directa de `DBManager(Config.DB_SQLITE_PATH, ...)` por el repositorio PostgreSQL configurado.
- [x] Evitar crear engines duplicados para el servicio de reservas y el webhook.
- [x] Mantener las sesiones de base de datos cortas; nunca mantener una transacción abierta esperando voz o confirmación humana.
- [x] Mantener la comprobación preliminar para experiencia de usuario, pero repetir siempre la comprobación dentro de la transacción final.
- [x] Adaptar serialización de fechas para que el resto del sistema reciba los formatos esperados.
- [x] Actualizar el flujo de seis dígitos.
- [x] Enviar WhatsApp/SMS solo después del commit.
- [x] Si el envío de mensajería falla, no revertir una reserva ya confirmada; registrar claramente el fallo para un futuro mecanismo de reintento.
- [x] Corregir el flujo clásico de modificación para conservar o aplicar correctamente `ubicacion_id`; actualmente puede perder la zona al modificar.
- [x] Mantener las llamadas externas simuladas en tests locales.

## Verificaciones obligatorias

- [x] Crear una reserva por flujo clásico.
- [x] Crear una reserva mediante herramienta Live.
- [x] Consultar por código y por nombre.
- [x] Modificar fecha, hora, comensales y ubicación.
- [x] Cancelar por voz/herramienta.
- [x] Cancelar por respuesta WhatsApp simulada.
- [x] Confirmar que no se envía comprobante si el commit falla.
- [x] Confirmar que una reserva comprometida permanece confirmada si falla el mock de mensajería.

---

# Hito 6 — Migración de tests a PostgreSQL

## Objetivo

Eliminar los tests acoplados a internals de SQLite y validar las garantías reales de PostgreSQL.

## Estrategia

- Los tests unitarios puros no necesitan base de datos.
- Los tests de persistencia e integración usan una base PostgreSQL desechable.
- Puede usarse el PostgreSQL de Compose con una base exclusiva de tests o Testcontainers si su coste y estabilidad están justificados.
- No simular PostgreSQL con SQLite en memoria.
- Cada test debe aislarse mediante rollback o truncado seguro de tablas, respetando claves foráneas.

## Tareas

- [x] Crear fixtures centralizadas en `tests/conftest.py`.
- [x] Eliminar imports de `sqlite3` en tests.
- [x] Eliminar acceso directo a `_get_connection`.
- [x] Reemplazar placeholders `?` y SQL específico de SQLite.
- [x] Separar claramente tests offline de tests live con credenciales.
- [x] Crear test de instalación limpia: base vacía → migración → seed → reserva.
- [x] Crear test de concurrencia entre procesos o conexiones independientes, no solo hilos que compartan un lock Python.

## Matriz mínima obligatoria

### Esquema

- [x] migración desde base vacía;
- [x] restricciones NOT NULL, CHECK, UNIQUE y FK;
- [x] exclusión de periodos solapados;
- [x] periodos contiguos permitidos.

### Disponibilidad

- [x] una mesa exacta;
- [x] combinación de varias mesas;
- [x] menor exceso de capacidad;
- [x] desempate por menor número de mesas;
- [x] separación entre Comedor y Terraza;
- [x] alternativas horarias.

### Concurrencia

- [x] lanzar al menos 10 intentos simultáneos contra una sola mesa y franja;
- [x] exactamente uno puede confirmar;
- [x] no quedan reservas huérfanas de mesas;
- [x] no quedan transacciones abortadas en el pool;
- [x] repetir el test varias veces para reducir falsos positivos.

### Modificación y cancelación

- [x] modificación exitosa;
- [x] modificación que pierde una carrera;
- [x] rollback conserva asignación previa;
- [x] cancelación libera mesa;
- [x] doble cancelación idempotente.

### Tiempo

- [x] conversión `Europe/Madrid` ↔ UTC;
- [x] cambio de día al convertir zona;
- [x] reservas pasadas excluidas;
- [x] duración exacta;
- [x] comparación sin datetimes naive.

### Códigos y búsquedas

- [x] código de seis dígitos;
- [x] reintento de colisión forzada;
- [x] consulta por teléfono normalizado;
- [x] consulta por nombre y código;
- [x] códigos cancelados no devuelven reserva activa.

## Verificaciones obligatorias

```powershell
python -m pytest -q
```

- [x] Todos los tests offline y PostgreSQL pasan.
- [x] Los tests que requieren APIs externas están marcados y documentados, no cuentan como validación local obligatoria.
- [x] No se ha rebajado ninguna aserción para hacer pasar la suite.

---

# Hito 7 — Eliminación definitiva de SQLite

## Objetivo

Dejar una sola arquitectura de persistencia.

## Tareas

- [x] Eliminar `import sqlite3` de producción y tests.
- [x] Eliminar `DB_SQLITE_PATH`, `SCHEMA_SQL_PATH`, WAL, locks y migraciones ad hoc de SQLite.
- [x] Eliminar `schema.sql` después de verificar Alembic.
- [x] Eliminar del workspace los archivos runtime `*.db`, `*.db-wal` y `*.db-shm`; no contienen datos que deban conservarse.
- [x] Mantener reglas de `.gitignore` que impidan reintroducir esos archivos.
- [x] Actualizar `docs/reservas.md`, README y comentarios que mencionen SQLite.
- [x] Eliminar helpers públicos que solo existían para que los tests manipulasen conexiones SQLite.
- [x] Revisar el plan de refactorización anterior y corregir únicamente las secciones que afirmen que SQLite sigue siendo el runtime deseado.

## Verificaciones obligatorias

```powershell
rg -n -i "sqlite|DB_SQLITE_PATH|SCHEMA_SQL_PATH|journal_mode|PRAGMA|AUTOINCREMENT|datetime\('now'" Restaurantes/RestaurantesBackend
Get-ChildItem Restaurantes/RestaurantesBackend -Recurse -File -Include *.db,*.db-wal,*.db-shm
```

- [x] La búsqueda no devuelve referencias activas, salvo documentación histórica explícitamente identificada como tal.
- [x] No quedan archivos SQLite en el árbol de trabajo.
- [x] El backend falla de forma clara si PostgreSQL no está disponible; nunca crea una base local como fallback.

---

# Hito 8 — Dockerfile de producción

## Objetivo

Construir una imagen reproducible, pequeña y apta para Cloud Run.

## Tareas

- [x] Crear `Restaurantes/RestaurantesBackend/Dockerfile` con imagen base Python slim fijada a una versión concreta.
- [x] Instalar solo librerías del sistema realmente necesarias y limpiar cachés de paquetes en la misma capa.
- [x] Copiar primero requirements para aprovechar caché.
- [x] Instalar dependencias con `--no-cache-dir`.
- [x] Copiar únicamente el backend y recursos necesarios.
- [x] Crear y usar usuario no root.
- [x] Establecer `PYTHONUNBUFFERED=1` y `PYTHONDONTWRITEBYTECODE=1`.
- [x] Hacer que el servidor escuche `0.0.0.0` y `PORT`, con valor local 8080.
- [x] Usar un solo worker por contenedor inicialmente; Cloud Run escala mediante instancias y las sesiones WebSocket son de larga duración.
- [x] Añadir `.dockerignore` para `.git`, entornos virtuales, cachés, tests si no son necesarios en runtime, logs, `.env`, secretos, SQLite y artefactos de audio generados no requeridos.
- [x] Confirmar si `sounddevice`, `marker-pdf` y herramientas pesadas son necesarias al importar el servidor. Separarlas de producción si no participan en telefonía Cloud Run.
- [x] No incluir Cloud SQL Auth Proxy dentro de la imagen.
- [x] No ejecutar migraciones automáticamente en `CMD`.

## Health checks y ciclo de vida

- [x] Añadir `/health/live`, que comprueba únicamente que el proceso responde.
- [x] Añadir `/health/ready`, que ejecuta una consulta ligera a PostgreSQL con timeout corto.
- [x] No exponer secretos ni detalles de excepción en estos endpoints.
- [x] Integrar lifespan de FastAPI para inicialización controlada y `engine.dispose()` al apagar.
- [x] Manejar SIGTERM mediante el cierre normal de Uvicorn.

## Verificaciones obligatorias

```powershell
Set-Location Restaurantes/RestaurantesBackend
docker build --pull -t alchify-backend:local .
docker image inspect alchify-backend:local
docker run --rm alchify-backend:local python -c "import alchify.telephony.server"
```

- [x] La build termina desde un checkout limpio (`git archive HEAD` del commit `978c646`).
- [x] El import de la aplicación funciona dentro de la imagen.
- [x] El usuario efectivo del contenedor no es root.
- [x] `docker history` no muestra secretos ni URLs reales.
- [x] La imagen no contiene `.env`, `private_secrets.py`, `*.db`, `*.db-wal` ni `*.db-shm`.

---

# Hito 9 — Stack Docker completo y pruebas desde contenedores

## Objetivo

Demostrar que un desarrollador puede levantar el sistema sin instalar PostgreSQL ni dependencias Python en el host.

## Tareas

- [x] Añadir servicio `backend` a Compose construido desde el Dockerfile.
- [x] Pasar configuración local mediante variables o `.env` ignorado.
- [x] Configurar dependencia de PostgreSQL healthy.
- [x] Ejecutar migración como paso finito anterior al backend, no desde cada réplica.
- [x] Publicar el backend en `localhost:8080`.
- [x] Añadir política de reinicio apropiada solo si aporta valor local.
- [x] Documentar arranque, logs, migración, tests, parada y reset limpio.

## Prueba de instalación limpia obligatoria

La prueba debe empezar sin volumen anterior. Validar cuidadosamente que el nombre del proyecto Compose pertenece a Alchify antes de eliminar el volumen local.

```powershell
Set-Location Restaurantes/RestaurantesBackend
docker compose down -v
docker compose build --no-cache backend
docker compose up -d postgres
docker compose run --rm migrate
docker compose up -d backend
docker compose ps
Invoke-WebRequest http://localhost:8080/health/live
Invoke-WebRequest http://localhost:8080/health/ready
docker compose logs --no-color backend
```

- [x] Los dos health checks responden correctamente desde una instalación limpia.
- [x] Los logs no contienen traceback ni secretos en el stack actual.
- [x] Se puede crear, consultar, modificar y cancelar una reserva usando el repositorio del backend del contenedor.
- [x] Reiniciar backend no pierde datos.
- [x] Escalar localmente a dos procesos/contenedores no permite double booking.
- [x] Detener PostgreSQL hace fallar readiness; restaurarlo recupera el servicio sin reconstruir la imagen.

---

# Hito 10 — Preparación explícita para Cloud Run y Cloud SQL

## Objetivo

Dejar el artefacto listo para desplegar sin crear aún infraestructura real.

## Tareas

- [x] Documentar conexión local por TCP y conexión futura a Cloud SQL.
- [x] Documentar el uso de la integración Cloud SQL/Cloud SQL Connector y service account con privilegios mínimos.
- [x] Documentar Secret Manager para credenciales si no se usa autenticación IAM de base de datos.
- [x] Documentar que Cloud Run y Cloud SQL deben compartir región.
- [x] Mantener pool inicial pequeño: 5 conexiones y 2 de overflow por instancia como máximo inicial.
- [x] Documentar un límite inicial de instancias Cloud Run para proteger el máximo de conexiones PostgreSQL.
- [x] Mantener `min-instances=0` durante pruebas de coste, salvo que las llamadas reales demuestren que el cold start perjudica el servicio.
- [x] Documentar que WebSocket `/media` requiere timeout de Cloud Run compatible con la duración máxima de llamada.
- [x] Preparar un comando de migración independiente apto para CI/CD o Cloud Run Job.
- [x] Añadir protección para que una revisión del backend con schema antiguo no se declare ready.
- [x] Documentar backups, point-in-time recovery y alta disponibilidad como decisiones de infraestructura posteriores.

## Verificaciones obligatorias

- [x] Ninguna ruta de ejecución depende de `localhost`, rutas Windows o archivos escribibles del contenedor.
- [x] `PORT` puede cambiarse sin modificar código.
- [x] La imagen funciona con filesystem de aplicación de solo lectura, salvo `/tmp` si alguna biblioteca lo necesita.
- [x] El proceso funciona sin credenciales de desarrollo incluidas en la imagen.
- [x] La documentación distingue claramente migración de esquema y arranque del servicio.

---

# Hito 11 — Validación final y cierre

## Objetivo

No dar la migración por terminada hasta demostrar el resultado de extremo a extremo.

## Orden obligatorio de validación

1. Base y volumen completamente nuevos.
2. Build Docker sin caché.
3. PostgreSQL healthy.
4. Alembic hasta `head`.
5. Seed exacto de ubicaciones y mesas.
6. Suite unitaria e integración PostgreSQL.
7. Test concurrente repetido.
8. Backend en contenedor.
9. Health checks.
10. CRUD completo de reserva.
11. Flujos conversacional, Live simulado y WhatsApp simulado.
12. Reinicio y recuperación de conexiones.
13. Búsqueda final de SQLite y secretos.

## Comandos mínimos de cierre

```powershell
git status --short
git diff --check
rg -n -i "sqlite|DB_SQLITE_PATH|SCHEMA_SQL_PATH|PRAGMA" Restaurantes/RestaurantesBackend
python -m pytest -q
docker compose config
docker compose build --no-cache backend
docker compose up -d postgres
docker compose run --rm migrate
docker compose up -d backend
docker compose ps
Invoke-WebRequest http://localhost:8080/health/live
Invoke-WebRequest http://localhost:8080/health/ready
docker compose logs --no-color backend
```

Añadir además una prueba concurrente explícita si no forma parte de `pytest` por defecto.

## Criterios finales de aceptación

- [x] Cero dependencias o rutas activas de SQLite.
- [x] Cero datos migrados desde SQLite.
- [x] PostgreSQL se crea únicamente mediante Alembic.
- [x] Seed versionado, determinista e idempotente.
- [x] Operaciones de reserva atómicas.
- [x] Restricción PostgreSQL antisolapamiento activa.
- [x] Test multiproceso demuestra ausencia de double booking.
- [x] Modificación fallida preserva la reserva anterior.
- [x] Cancelación libera mesas y es idempotente.
- [x] Búsqueda telefónica indexada.
- [x] Fechas conscientes de `Europe/Madrid` y almacenadas en UTC.
- [x] Códigos de seis dígitos con retry de colisión.
- [x] Suite local completa en verde (`105 passed, 6 skipped` externos).
- [x] Imagen Docker reproducible y no root.
- [x] Stack Compose arranca desde cero.
- [x] Health checks correctos.
- [x] No hay secretos en Git, imagen, logs ni `docker history`.
- [x] README contiene instrucciones verificadas y copiables.
- [x] El informe final incluye comandos ejecutados, resultados y cualquier test externo omitido.

Si alguna condición no puede comprobarse por ausencia de Docker, credenciales o una dependencia externa, debe marcarse como bloqueada y no como completada.

---

## 5. Pruebas manuales mínimas de negocio

Ejecutar con fechas futuras válidas según el horario del restaurante:

1. Crear reserva de 2 personas en Comedor.
2. Crear reserva de 6 personas que combine mesas.
3. Intentar ocupar una mesa durante un periodo solapado.
4. Crear una reserva justo cuando termina otra.
5. Consultar por código.
6. Consultar por nombre.
7. Consultar por teléfono con `+34`, espacios y prefijo `whatsapp:`.
8. Modificar comensales manteniendo hora.
9. Mover reserva entre Comedor y Terraza.
10. Intentar una modificación sin disponibilidad y comprobar rollback.
11. Cancelar y volver a reservar la mesa liberada.
12. Repetir cancelación.
13. Forzar colisión de código mediante mock y comprobar retry.
14. Lanzar diez creaciones concurrentes sobre una única mesa.

Guardar IDs, códigos y resultados sin registrar teléfonos reales.

---

## 6. Riesgos que deben vigilarse

### Double booking

No considerar resuelto el problema solo porque existe `SELECT FOR UPDATE`. La restricción `EXCLUDE` debe existir y tener un test directo.

### Bloqueos y deadlocks

Bloquear mesas siempre en orden ascendente. En modificaciones, bloquear primero la reserva y después las mesas de forma consistente. Capturar y probar reintentos acotados solo para errores transitorios identificados.

### Pool multiplicado por Cloud Run

Cada instancia crea su propio pool. El máximo teórico es:

```text
max_instancias * (DB_POOL_SIZE + DB_MAX_OVERFLOW)
```

Debe quedar por debajo del límite configurado en PostgreSQL, dejando conexiones para migraciones y administración.

### WebSocket y operaciones síncronas

SQLAlchemy/psycopg será síncrono en esta primera migración para reducir superficie de cambio. Las operaciones deben ser breves y no mantener conexiones durante espera de audio. Si las métricas muestran bloqueo del event loop, se podrá migrar posteriormente la capa a async o ejecutar el tramo síncrono en un threadpool controlado; no mezclar ambos modelos a medias en este plan.

### Dependencias pesadas

`sounddevice`, conversores de PDF y herramientas de generación pueden inflar o romper la imagen slim. Verificar imports reales del servidor y dejar fuera de producción lo que solo se use localmente, sin romper generación o pruebas documentadas.

### Hora local

Cloud Run suele ejecutar en UTC. No depender de la zona horaria del sistema operativo ni de `datetime.now()` sin `tzinfo`.

### Arranque simultáneo

No ejecutar DDL o seed desde cada proceso web. Alembic y el seed deben completarse antes de servir tráfico.

---

## 7. Entrega esperada de Antigravity

La entrega final debe incluir:

- lista breve de archivos creados, modificados y eliminados;
- decisiones que se hayan desviado de este plan, con justificación técnica;
- salida resumida de `pytest`;
- resultado del test concurrente y número de intentos exitosos;
- resultado de build y arranque Docker desde cero;
- resultado de health checks;
- confirmación de la búsqueda global de SQLite;
- pruebas externas no ejecutadas y motivo;
- instrucciones exactas para que otra persona reproduzca la validación.

No aceptar como evidencia frases como “debería funcionar”. Cada criterio obligatorio debe estar respaldado por un comando ejecutado o un test automatizado.
