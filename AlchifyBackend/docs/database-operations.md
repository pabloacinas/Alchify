# Operaciones de esquema y configuración física

Alembic es la única autoridad para crear o cambiar el esquema PostgreSQL.
El servicio web no ejecuta DDL al arrancar y el seed solo sincroniza de forma
idempotente la configuración versionada de `restaurant/config.py`.

## Zona horaria

El servicio `postgres` de Compose presenta los campos `TIMESTAMPTZ` en
`RESTAURANT_TIMEZONE` (por defecto, `Europe/Madrid`). Los instantes se guardan
de forma segura en UTC: una reserva a las 21:30 de Madrid en agosto se verá
como `21:30:00+02`, no como una hora distinta. Para que el cambio se aplique a
un contenedor ya creado, se debe recrear el servicio PostgreSQL.

## Instalación y migración

```powershell
alembic upgrade head
python -m alchify.database.seed
```

En Compose y CI/CD estos comandos se ejecutan mediante la imagen `migrate`.
No se debe ejecutar el Job de migración una vez por cada réplica web.

## Cambios futuros de mesas y ubicaciones

- Cambios de nombre o altas de mesas se revisan en `restaurant/config.py` y se
  aplican mediante el seed idempotente.
- Cambios estructurales, eliminación de ubicaciones, cambios de constraints o
  transformaciones que afecten datos se implementan como una nueva revisión
  Alembic revisada y reversible cuando sea posible.
- El seed no elimina mesas ni ubicaciones existentes, para no romper el
  historial de reservas. Una baja funcional se representa mediante `activa` o
  una migración explícita con revisión operativa.
- Antes de producción se ejecuta la migración en una base restaurada o de
  staging y se verifica `alembic current == alembic heads`.

No existe una ruta SQLite ni una migración de datos histórica. Una base nueva
se crea desde cero con Alembic y la configuración física del restaurante.

## Historial de llamadas

Las revisiones Alembic de historial crean `llamadas`. La tabla usa un
identificador entero autoincremental, guarda el teléfono, una FK opcional
`reserva_id` hacia `reservas.id`, el código de confirmación y las métricas de
latencia en segundos con dos decimales. `log_crudo` conserva un registro
legible de la conversación y `log_real` una copia literal de la salida de
terminal de esa llamada, incluidos sus errores. Los identificadores de Twilio
y los campos duplicados de teléfono/restaurante no se persisten.

No se guardan audios ni payloads completos de Twilio/Gemini en esta tabla. La
retención automática queda deliberadamente pendiente: cualquier borrado
futuro deberá definirse mediante una política explícita y una tarea operativa
separada del proceso web.
