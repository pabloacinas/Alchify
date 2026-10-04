# Operaciones de esquema y configuración física

Alembic es la única autoridad para crear o cambiar el esquema PostgreSQL.
El servicio web no ejecuta DDL al arrancar. La configuración se aplica de forma
idempotente desde un manifiesto externo y el seed solo crea el usuario inicial.

## Zona horaria

Cada restaurante guarda su zona IANA en `restaurantes.timezone`. Los instantes
se persisten como `TIMESTAMPTZ` y las entradas/salidas se convierten usando el
snapshot runtime, con independencia de la zona del servidor PostgreSQL.
Backend y administrador fijan UTC en sus conexiones. Las fechas absolutas se
muestran en la zona del dispositivo; el calendario de servicio sigue la zona
del restaurante. Véase [la política de fechas](politica-fechas.md).

## Instalación y migración

```powershell
alembic upgrade head
python scripts/bootstrap_restaurant.py manifest.json
python -m alchify.database.seed
```

En CI/CD la imagen `migrate` ejecuta únicamente Alembic. El bootstrap y el alta
del usuario son operaciones administrativas separadas. No se ejecuta el Job de
migración una vez por restaurante ni por réplica web.

## Cambios futuros de mesas y ubicaciones

El plano visual se persiste en `ubicaciones.plano_*` y `mesas.plano_x/y`.
Los cambios de distribución se hacen desde la aplicación y no requieren
reconstrucción ni reinicio. La migración `f5b8c9d0e1f2` añade un trigger que
incrementa la versión del plano ante altas, bajas, renumeraciones, cambios
de capacidad o traslado de mesas; los cambios de coordenadas se versionan
por lote en el endpoint de guardado. Las escrituras administrativas y el
bootstrap no deben sobrescribir esos campos. El traslado limpia coordenadas;
una renumeración mediante creación de una fila sustituta debe copiarlas si
la zona sigue siendo la misma.

- Cambios de nombre o altas de mesas se realizan en PostgreSQL o reaplicando el
  manifiesto, sin reconstruir la imagen.
- Cambios estructurales, eliminación de ubicaciones, cambios de constraints o
  transformaciones que afecten datos se implementan como una nueva revisión
  Alembic revisada y reversible cuando sea posible.
- El bootstrap no elimina mesas ni ubicaciones existentes. Eliminar una mesa
  desde la aplicación o el administrador borra físicamente su fila y sus
  asignaciones en `reservas_mesas`, en una sola transacción. Las reservas
  permanecen registradas, pero pierden la asignación a esa mesa. No se conserva
  una fila de mesa desactivada como resultado del borrado.
- Se admite un inventario vacío. Las mesas antiguas que ya estaban desactivadas
  se pueden eliminar con el mismo endpoint o desde el administrador; no hay
  limpieza automática de datos existentes.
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
