# Operaciones de esquema y configuración física

Alembic es la única autoridad para crear o cambiar el esquema PostgreSQL.
El servicio web no ejecuta DDL al arrancar. El manifiesto aplica configuración del restaurante y el seed crea el usuario
inicial; para los tenants de demostración puede insertar datos comerciales
ausentes. Son operaciones explícitas separadas de Alembic, no DDL en runtime.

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

El plano visual se persiste en `ubicaciones.plano_*`, `mesas.plano_x/y`,
`mesas.plano_rotacion` y `mesas.plano_sillas` (migración `d9f2a3b4c5e6`).
Los cambios de distribución se hacen desde la aplicación y no requieren
reconstrucción ni reinicio. La migración `f5b8c9d0e1f2` añade un trigger que
incrementa la versión del plano ante altas, bajas, renumeraciones, cambios
de capacidad o traslado de mesas; los cambios de coordenadas se versionan
por lote en el endpoint de guardado. Las escrituras administrativas y el
bootstrap no deben sobrescribir esos campos. El traslado limpia coordenadas,
giro y sillas; cambiar capacidad regenera las sillas conservando el giro.
Una renumeración conserva la fila y su PK, la geometría y las asignaciones.

La migración `b3d6e7f8a9c0` añade `ubicaciones.plano_fondo_ancho` y
`plano_fondo_alto`. Ambos NULL mantienen el ajuste automático de los fondos
existentes; valores explícitos representan ancho y alto independientes, >= 1
y hasta 10000, con fondo presente. Las medidas se versionan y guardan
junto con el plano; quitando el fondo se limpian. Los clientes antiguos,
bootstrap y las actualizaciones administrativas de ubicación conservan los
valores existentes. Publicación: migración global, backend y aplicación.

La revisión `ab13c4d5e6f7` convierte `reservas_mesas.mesa_id` en `mesa_pk`,
con una FK compuesta de restaurante y PK. `mesas.id` es exclusivamente el
número visible. `restaurantes.numeracion_por_zona` permite repetirlo entre
zonas; por defecto sigue siendo único en todo el restaurante. Los triggers
serializan las escrituras SQL del inventario y los cambios de modo mediante
el restaurante, y rechazan volver al modo global mientras existan duplicados.
La reversión Alembic también comprueba esos duplicados antes de modificar nada.

El cliente utiliza `mesa_pks` para reservas y `pk` para posiciones del plano.
Las operaciones de mesas existentes usan `/api/v1/mesas/por-pk/{pk}`; las rutas
anteriores por número devuelven 410. El modo se consulta o actualiza con
`GET/PATCH /api/v1/ajustes/mesas` y desde la configuración del administrador,
que guarda modo, inventario y auditoría en una transacción. Las notificaciones
nuevas guardan PK, número y zona; las históricas siguen siendo legibles.

Los roles que escriben inventario necesitan UPDATE sobre `restaurantes`
además de sus permisos sobre mesas, asignaciones y la secuencia de PK. La
auditoría requiere SELECT/INSERT, nunca UPDATE/DELETE para el administrador.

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

La migración `c4e7f8a9b0d1` permite ampliar el fondo más allá del lienzo,
con un máximo de 10000 unidades por lado. Permanece centrado y se recorta
visualmente lo que excede el plano; mesas, sillas y lienzo conservan su geometría.
Publicar primero migración y backend, después la aplicación.

La migración `d5f8a9b0c1e2` añade desplazamientos `plano_fondo_x/y`
(default 0). GET/PUT del plano exponen `fondo_x/y`, relativos al centro,
entre -10000 y 10000. Omitirlos conserva su valor; quitar el fondo los
restablece. El editor ofrece flechas para mover la imagen, Centrar fondo
y Ampliar vista del plano para ocupar el panel central conservando el
borrador y los controles. Guardar/Cancelar incluye el desplazamiento.


## Carta, pedidos y outbox

El [modelo de datos vigente](modelo-de-datos.md) describe las tablas y relaciones.
Las nuevas tablas son `productos_pedido`, `pedidos` y `pedido_lineas`. Las
migraciones amplían `notification_events`, `message_deliveries` y
`whatsapp_chat_sessions`; la última añade `disponible_para_pedidos`.

El alta de un restaurante no requiere otra migración si el esquema compartido
ya está actualizado. La carta es una carga de datos por tenant y no está en el
bootstrap. Usar la API/app de carta o una operación administrativa con auditoría,
control de duplicados y verificación posterior. El mínimo y las políticas
`ORDERS_*` solo están en el entorno; no crear overrides en la BD.

No reescribir `pedido_lineas` cuando cambie el catálogo. Mantener sus FKs y el
histórico; desactivar un producto o modalidad no elimina pedidos. Los scripts de
limpieza de desarrollo incluyen pedidos/outbox y son destructivos: comprobar
el destino y no ejecutarlos sobre producción para preparar una prueba.

La revisión esperada se consulta en `Config` y Alembic, no en un informe antiguo.
Para una migración comprobar instalación limpia y actualización desde el head
anterior con datos representativos, incluidos defaults de columnas nuevas.
Ver [pruebas](pruebas.md). No marcar una revisión a mano para ocultar un fallo.
