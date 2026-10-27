# Plan de API para la aplicación de gestión del restaurante

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

## Objetivo y alcance

Exponer una API HTTP versionada para que la futura aplicación web responsive
del personal consulte y gestione reservas. Este documento no autoriza a crear
el frontend ni a cambiar los flujos conversacionales de teléfono, Gemini Live,
WhatsApp o SMS.

La primera versión cubre la operativa de reservas de un único restaurante:

- consultar reservas y su disponibilidad;
- crear, modificar y cancelar reservas;
- consultar ubicaciones y mesas asignadas;
- usar las reglas actuales de horarios, capacidad, asignación y concurrencia.

La autenticación y los distintos roles se preparan en el contrato, pero no se
implementan en la primera entrega.

## Estado de partida confirmado

La migración PostgreSQL/Docker está cerrada. La API debe respetar estas
garantías ya existentes:

- PostgreSQL es la única persistencia; no hay fallback ni migración desde SQLite.
- Alembic es la única autoridad de esquema y se ejecuta fuera del proceso web.
- `PostgresRepository` concentra las transacciones, bloqueos y la restricción
  `EXCLUDE` contra doble reserva de mesas.
- `ServicioReservasReal` es la fachada que usan los canales actuales; la capa
  HTTP no debe hablar directamente con SQLAlchemy ni con modelos ORM.
- Las fechas se guardan en UTC (`TIMESTAMPTZ`) y se interpretan para el
  restaurante con `RESTAURANT_TIMEZONE` (hoy, `Europe/Madrid`).
- El backend ya dispone de FastAPI, `/health/live`, `/health/ready`, Docker
  Compose y una imagen preparada para Cloud Run.
- La configuración de ubicaciones, mesas, horarios y duración vive en
  `restaurant/`; la API no debe duplicarla.

## Decisiones de diseño

1. Prefijo único: `/api/v1`. Los webhooks Twilio y health checks actuales se
   mantienen sin cambios fuera de este prefijo.
2. Las rutas convierten HTTP/Pydantic a casos de uso; no contienen SQL, reglas
   de asignación, normalización de teléfonos ni cálculo de alternativas.
3. Se añadirá una fachada explícita de gestión de reservas sobre
   `ServicioReservasReal`. Reutilizará sus métodos de escritura actuales y
   añadirá sólo lecturas que hoy no existen (listado paginado y detalle con
   mesas). No se expondrán los contratos heredados `*args/**kwargs` del
   repositorio como contrato público HTTP.
4. Las escrituras siguen siendo atómicas en PostgreSQL. Un conflicto de
   disponibilidad o una pérdida de carrera se devuelve como `409 Conflict`,
   nunca como éxito parcial.
5. Los modelos HTTP usan RFC 3339 con offset en las respuestas. Para facilitar
   la agenda, las peticiones de alta/modificación aceptan `fecha` (`YYYY-MM-DD`)
   y `hora` (`HH:MM`) locales del restaurante; el caso de uso centraliza la
   conversión. No se aceptan datetimes sin zona en la API.
6. Crear, modificar o cancelar desde el panel no enviará notificaciones de
   cliente por defecto en V1. La política de notificación se hará explícita en
   un caso de uso posterior (`notificar: true`) para evitar SMS/WhatsApp
   inesperados desde acciones administrativas.
7. La API se diseña como monorestaurante. La futura identidad incluirá un
   `restaurant_id` lógico en el contexto de autorización, pero no se añade una
   tabla multi-tenant ni se modifica el esquema actual por anticipado.

## Contrato propuesto

### Recursos de lectura

| Método y ruta | Finalidad | Respuesta principal |
| --- | --- | --- |
| `GET /api/v1/reservas` | Agenda filtrable por rango, estado, ubicación, nombre o teléfono | `ReservaResumen[]` paginado |
| `GET /api/v1/reservas/{id}` | Detalle administrativo | `ReservaDetalle` con mesas |
| `GET /api/v1/disponibilidad` | Combinación disponible y alternativas | `DisponibilidadRespuesta` |
| `GET /api/v1/ubicaciones` | Ubicaciones y mesas activas | `Ubicacion[]` |
| `GET /api/v1/mesas` | Inventario de mesas, inicialmente sólo lectura | `Mesa[]` |

Parámetros del listado: `desde`, `hasta`, `estado`, `ubicacion_id`, `q`,
`limit` y `cursor`. El rango será obligatorio o tendrá un límite corto por
defecto para no permitir barridos completos accidentales.

### Escrituras

| Método y ruta | Cuerpo | Resultado |
| --- | --- | --- |
| `POST /api/v1/reservas` | `ReservaCrear` | `201 ReservaDetalle` |
| `PATCH /api/v1/reservas/{id}` | `ReservaActualizar` parcial | `200 ReservaDetalle` |
| `POST /api/v1/reservas/{id}/cancelacion` | `CancelacionReserva` opcional | `200 ReservaDetalle` |

`ReservaCrear` contiene `fecha`, `hora`, `personas`, `nombre`, `telefono` y
`ubicacion_id`. El código de confirmación, `inicio`, `fin`, estado y mesas son
salida del servidor. `ReservaActualizar` permite cambiar fecha, hora, personas
y ubicación; el caso de uso carga los datos actuales, aplica el parche y usa
la modificación atómica existente. Nombre y teléfono se dejan fuera hasta que
la lógica de modificación los soporte de forma explícita y probada.

`ReservaResumen` incluye: `id`, `inicio`, `fin`, `fecha_local`, `hora_local`,
`personas`, `nombre`, `telefono`, `estado`, `codigo_confirmacion` y
`ubicacion`. `ReservaDetalle` añade `mesas` (`id`, `capacidad`) y marcas de
auditoría disponibles (`creado_en`, `actualizado_en`).

### Errores estables

- `400`: rango o combinación de parámetros inválida.
- `404`: reserva o ubicación inexistente.
- `409`: sin disponibilidad, conflicto de concurrencia o estado no modificable.
- `422`: validación Pydantic.
- `503`: PostgreSQL o la revisión Alembic no están listos.

Las respuestas de error tendrán una estructura uniforme con `code`, `message`
e `details` sin filtrar excepciones SQL ni secretos.

## Estructura de archivos propuesta

```text
Restaurantes/RestaurantesBackend/alchify/
|- api/
|  |- __init__.py
|  |- router.py                 # agrega routers bajo /api/v1
|  |- dependencies.py           # servicio, contexto de usuario futuro
|  |- errors.py                 # traducción dominio -> HTTP
|  |- schemas/
|  |  |- reservas.py
|  |  |- disponibilidad.py
|  |  `- ubicaciones.py
|  `- routers/
|     |- reservas.py
|     |- disponibilidad.py
|     `- ubicaciones.py
|- reservations/
|  |- service.py                # fachada existente para canales actuales
|  `- management_service.py     # casos de uso explícitos del panel
`- database/
   `- repository.py             # sólo consultas/mutaciones PostgreSQL
```

`server.py` sólo incorporará el router. Las rutas no reutilizarán objetos
globales de WhatsApp ni el gestor conversacional.

## Hitos de implementación

### Hito A — Contrato y esqueleto HTTP

- Definir schemas Pydantic, respuestas de error y OpenAPI.
- Crear router `/api/v1` sin modificar Twilio, WhatsApp ni `/health/*`.
- Añadir la dependencia de contexto de usuario como interfaz vacía/documentada,
  sin inventar autenticación.
- Comprobar que la imagen Docker sigue importando y que OpenAPI lista las rutas.

### Hito B — Casos de uso y consultas

- Crear `management_service.py` como adaptador fino sobre la fachada actual.
- Añadir al repositorio únicamente consultas necesarias: listado por rango y
  filtros, detalle por ID y asignaciones de mesa.
- Mantener filtrado, orden y paginación en el repositorio; serializar en API.
- Comprobar que las consultas no bloquean filas ni mantienen sesiones abiertas.

### Hito C — Disponibilidad

- Exponer disponibilidad y alternativas reutilizando
  `encontrar_combinacion_mesas_disponibles` y `buscar_huecos_alternativos`.
- Validar ubicación, horario, fecha futura y número de personas con los
  validadores compartidos.
- Comprobar fechas Madrid/UTC y separación Comedor/Terraza.

### Hito D — Crear, modificar y cancelar

- Conectar `POST`, `PATCH` y cancelación al caso de uso de gestión.
- Reutilizar las transacciones, locks y `EXCLUDE` existentes; no reconstruir
  asignación de mesas en el router.
- Definir explícitamente la notificación administrativa y mantenerla apagada
  por defecto hasta tener requisito de negocio.
- Mapear conflictos a `409` y comprobar idempotencia de cancelación.

### Hito E — Seguridad, auditoría y entrega frontend

- Añadir autenticación real y roles (`consulta`, `gestión`, `administración`)
  como dependencia, sin cambiar rutas ni casos de uso.
- Añadir usuario responsable/auditoría cuando exista una decisión de esquema.
- Configurar CORS sólo para los orígenes del frontend desplegado; nunca `*` con
  credenciales.
- Documentar OpenAPI, ejemplos y reglas de compatibilidad de `/api/v1`.

## Matriz de pruebas obligatoria

- Tests de rutas con PostgreSQL real y `TEST_DATABASE_URL`, sin SQLite.
- Listado paginado, filtros y detalle con mesas.
- Disponibilidad exacta, alternativa y ubicación distinta.
- Alta concurrente: uno gana y el otro recibe `409`; no quedan huérfanas.
- Modificación sin disponibilidad conserva la reserva original.
- Cancelación doble idempotente y mesa nuevamente disponible.
- Validación de fecha/hora/zona y teléfonos normalizados.
- Ausencia de envío de SMS/WhatsApp por defecto desde la API.
- `pytest -q`, `alembic check`, build Docker y `/health/*` siguen en verde.

## Límites explícitos de V1

- No gestión de usuarios, contraseñas o permisos reales todavía.
- No CRUD de mesas/ubicaciones: el inventario sigue siendo configuración
  versionada y migraciones operativas.
- No multi-restaurante, facturación, analytics ni edición de horarios.
- No exponer endpoints que hagan DDL, ejecuten seed o Alembic.
