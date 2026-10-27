# Auditoría de fechas, UTC y zonas horarias

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

Fecha: 4 de octubre de 2026. Componentes principales: backend, administrador y aplicación de personal.

> Este documento conserva el diagnóstico previo a la corrección. La política aplicada y los cambios de publicación se describen en [politica-fechas.md](politica-fechas.md).

## Resultado

El almacenamiento de instantes en PostgreSQL es correcto por tipo: la base real usa `TIMESTAMPTZ`, cuyo valor interno es UTC. Sin embargo, las conexiones SQL, las respuestas del backend y la presentación no siguen una política uniforme. Hay defectos reproducibles en el administrador, las fechas relativas del gestor textual y la aritmética de reservas durante cambios de hora.

Se realizó una auditoría, sin corregir código, cambiar configuración, desplegar ni modificar datos de producción. Los cambios que ya existían en el checkout se conservaron. Las conclusiones sobre código corresponden a ese checkout; no se ha contrastado cada archivo con la imagen desplegada.

## Método y alcance

1. Lectura de instrucciones, README, manifiestos de dependencias y documentación de esquema, arquitectura y despliegue.
2. Revisión de migraciones Alembic, modelos ORM, conexiones, repositorios, API, reservas, facturación, analítica, notificaciones, voz y adaptador CoverManager.
3. Seguimiento de las fechas desde la persistencia hasta los Server Components y Client Components de Next.js y las pantallas Expo.
4. Consulta de metadatos y una muestra temporal en Cloud SQL mediante una transacción `REPEATABLE READ READ ONLY`, terminada con `ROLLBACK`.
5. Ejecución de pruebas existentes y reproducciones en memoria usando las funciones reales del checkout.

No se realizó una revisión fila por fila de todo el histórico, una sesión de navegador autenticada ni una llamada real a Twilio, Gemini o CoverManager. Los componentes experimentales y el estudio de vídeo quedan fuera del recorrido operativo auditado.

## Base real comprobada

Instancia: `alchify:europe-southwest1:alchify-database`. Base: `alchify`. PostgreSQL: `16.14`.

La consulta de `information_schema.columns` para el esquema `public` dio:

| Tipo | Columnas | Interpretación |
| --- | ---: | --- |
| `timestamp with time zone` | 72 | Instantes absolutos, almacenados internamente en UTC. |
| `timestamp without time zone` | 0 | No existen columnas de instantes sin zona en este esquema. |
| `date` | 3 | Fechas de calendario, sin hora. |
| `time without time zone` | 4 | Horas locales de los horarios del restaurante. |
| `tstzrange` | 1 | Intervalo absoluto para exclusión de reservas de mesas. |

Las fechas son `billing_subscriptions.starts_on`, `fx_rates.rate_date` y `restaurant_schedule_exceptions.service_date`. Las cuatro horas están en `restaurant_schedule_periods` y `restaurant_schedule_exceptions`. Es apropiado que estos campos sean `DATE`/`TIME`: una apertura a las 13:00 es una regla local que cambia su equivalencia UTC según la fecha.

La revisión de producción, el head Alembic local y `Config.EXPECTED_SCHEMA_REVISION` coinciden: `e4a7b8c9d0e1`.

Configuración real obtenida de `pg_db_role_setting`:

```text
database=alchify, role=all, setconfig=[TimeZone=Europe/Madrid]
```

`current_setting('TimeZone')` devolvió `Europe/Madrid`. Los tres restaurantes guardan también `Europe/Madrid` en `restaurantes.timezone`.

Muestra de un mismo instante de llamada, sin datos personales:

```text
Salida de sesión: 2026-10-02 16:45:14.273958+02
UTC:              2026-10-02 14:45:14.273958
Madrid:           2026-10-02 16:45:14.273958
```

Esto no significa que esté guardado incorrectamente con dos horas extra: son dos representaciones del mismo instante. PostgreSQL convierte el valor interno UTC a la zona de la sesión al devolverlo. [Documentación de PostgreSQL 16](https://www.postgresql.org/docs/16/datatype-datetime.html).

El 4 de octubre de 2026, `Europe/Madrid` tiene desplazamiento `+02:00`; no es un desplazamiento fijo para todo el año ni representa todas las zonas de España. La aplicación debe usar identificadores IANA y las reglas de la fecha correspondiente.

## Hallazgos

### 1. El administrador formatea instantes con la zona del servidor

Prioridad alta para corregir el comportamiento visible reportado.

- `AlchifyAdministrador/src/lib/formatters.ts:6`: `formatDateTime` usa `Intl.DateTimeFormat('es-ES', ...)` sin `timeZone`.
- `src/app/(admin)/llamadas/page.tsx:69`, `inicio/page.tsx:44`, `incidencias/page.tsx:69` y `restaurantes/[id]/page.tsx:132`: se ejecuta dentro de Server Components.
- La lectura SQL en `src/server/data.ts:284` convierte correctamente las fechas a ISO UTC con `toISOString()`; el problema aparece al generar el texto visible.

`es-ES` selecciona el idioma y formato, no la zona horaria. Sin `timeZone`, el formateador usa la zona del entorno donde se ejecuta. [Referencia de Intl](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/DateTimeFormat/DateTimeFormat).

Reproducción con la función real y el instante `2026-10-04T14:00:00Z`:

| Zona del proceso | Texto |
| --- | --- |
| UTC | `4 oct 2026, 14:00` |
| Europe/Madrid | `4 oct 2026, 16:00` |
| Atlantic/Canary | `4 oct 2026, 15:00` |
| America/New_York | `4 oct 2026, 10:00` |

Explica el síntoma descrito cuando el servidor renderiza en UTC. No se ha medido la zona del proceso de Vercel en esta revisión.

`components/audit-client.tsx:41` y `components/usage-editor.tsx:90` también formatean durante render. Aunque llevan `use client`, Next.js puede prerenderizarlos en servidor: una zona distinta en el navegador puede producir discrepancias de hidratación. No basta con añadir esa directiva. [Documentación de Next.js](https://nextjs.org/docs/app/getting-started/server-and-client-components).

Corrección propuesta: transportar ISO UTC y usar un componente compartido que aplique la zona del dispositivo después del montaje, con una salida inicial determinista. Cubrir llamadas, incidencias, actividad, auditoría y consumo. La fecha del formulario `datetime-local` requiere el mismo cuidado durante el render inicial.

### 2. La facturación y los contadores del administrador dependen de zonas distintas

Prioridad alta por divergencia funcional reproducible, aunque la facturación actual es informativa.

- `AlchifyAdministrador/src/server/billing.ts:20`: `currentCycle` toma por defecto la fecha UTC de `new Date().toISOString()`.
- `src/server/data.ts:140`: utiliza ese ciclo; la consulta de eventos en la línea 144 compara `TIMESTAMPTZ` con `$2::date` y `$3::date`.
- `data.ts:217`, `240`, `242`, `357`, `358` y `423`: `CURRENT_DATE`, `date_trunc` y conversiones implícitas desde `DATE` dependen de la zona de sesión SQL.
- `Restaurantes/RestaurantesBackend/alchify/billing/service.py:90`: el backend determina el día y ciclo en la zona del restaurante y convierte sus límites a UTC explícitamente.

Reproducción: a `2026-09-30T22:30:00Z` ya es 1 de octubre a las 00:30 en Madrid. Con inicio de suscripción el 1 de septiembre e intervalo mensual, el cálculo del administrador conserva septiembre; el cálculo basado en la fecha del restaurante cambia a octubre.

Actualmente la sesión PostgreSQL usa Madrid, mientras parte del cálculo Node usa UTC. Cambiar la zona SQL a UTC sin adaptar estas consultas desplazaría además los límites de «hoy», mes y consumo.

Corrección propuesta: determinar explícitamente la zona de cada periodo de negocio, calcular ambos límites como instantes UTC y parametrizarlos como `TIMESTAMPTZ`. Para pools con restaurantes en zonas distintas hay que definir la zona del acuerdo; una fecha UTC global o la zona del dispositivo no resuelve ese contrato.

### 3. La aplicación tiene Madrid fijado en operaciones de calendario

Prioridad media; el defecto queda oculto mientras todos los restaurantes sean de Madrid.

`AlchifyAplicacion/Web/src/lib/dates.ts:2` fija `RESTAURANT_TIME_ZONE = 'Europe/Madrid'`. Lo usan `localIsoDate`, `restaurantTime` e `isReservationTimeInPast`. Por tanto, «hoy», fechas mínimas y validación de horas pasadas siguen Madrid aunque el restaurante tenga otra zona.

`formatStartEnd` admite la zona del restaurante recibida por API y algunas pantallas se la pasan, pero la agenda y solicitudes muestran `hora_local` directamente. Las notificaciones usan `timeAgo`, que al mostrar una fecha absoluta sí utiliza la zona del dispositivo. Hay políticas diferentes dentro de la misma aplicación.

Corrección propuesta: eliminar el hardcodeo de las operaciones de negocio y usar la zona del restaurante autenticado. Para la presentación de instantes aplicar la zona del dispositivo conforme al objetivo del usuario. Al editar una reserva, convertir el valor mostrado al contrato de entrada o usar una entrada UTC explícita: la API actual interpreta `fecha`/`hora` como hora del restaurante.

No se debe cambiar solamente el formateador: mostrar una hora del dispositivo y reenviarla como si fuera hora del restaurante crearía reservas desplazadas.

### 4. El backend no normaliza todos los instantes a UTC en la capa de datos/API

Prioridad media para uniformar el contrato; los offsets explícitos conservan el instante correctamente.

`Restaurantes/RestaurantesBackend/alchify/database/repository.py:599` devuelve `inicio`/`fin` en UTC, pero `creado_en`, `actualizado_en`, `decidida_en` y `finalizada_en` se convierten a la zona del restaurante mediante `en_zona_local`. Los schemas Pydantic no añaden un serializador UTC común.

`alchify/notifications/service.py:61` devuelve directamente los `datetime` de la sesión. Su offset depende de PostgreSQL. `database/engine.py` configura el tenant, pero no fuerza UTC en la conexión; `AlchifyAdministrador/src/server/db.ts` tampoco fija la zona SQL.

`repository.py:106` acepta `datetime` sin zona y les asigna la del restaurante. `_version_coincide`, en la línea 96, elimina las zonas si uno de los valores carece de ella. Son tolerancias que hacen ambiguos los contratos internos, no pruebas de corrupción histórica.

Corrección propuesta: normalizar los instantes en los límites de persistencia y serialización, exigir valores conscientes de zona en los contratos de instantes y mantener `fecha_local`/`hora_local` como campos derivados explícitos. Los formularios de fecha y hora local siguen requiriendo una conversión con la zona del restaurante.

### 5. El gestor textual interpreta fechas relativas con el reloj del servidor

Prioridad media; reproducido en el flujo textual.

`Restaurantes/RestaurantesBackend/alchify/reservations/manager.py:589` y `:835` usan `datetime.now()` sin zona al preparar el prompt y extraer «hoy», «mañana» y días de semana. El flujo tiene un consumidor en `alchify/core/chat.py`. Voz Live y el chatbot WhatsApp poseen otros recorridos que sí consultan la zona del restaurante; no se atribuye este fallo a todos los canales.

Reproducción con el extractor real, reloj del servidor `2026-10-03T22:30:00Z` y restaurante en Madrid:

```text
Hora del restaurante: 04/10/2026 00:30
Petición: mañana
Fecha extraída: 04/10/2026
Fecha correcta: 05/10/2026
```

`reservations/providers/covermanager.py:293` también usa `date.today()` para el intervalo por defecto de búsquedas. Puede omitir el día local actual en zonas atrasadas respecto a UTC o incluir un día adicional en zonas adelantadas.

Corrección propuesta: obtener el instante UTC actual y derivar la fecha en la zona del restaurante antes de interpretar lenguaje o construir rangos locales. Mantener el contrato local exigido por el adaptador externo.

### 6. Las reservas tienen un riesgo al cruzar cambios de horario de verano

Prioridad media y condicionada a horarios que alcancen la transición nocturna. No se ha acreditado que afecte a reservas históricas ni que los horarios actuales permitan esos casos.

`Restaurantes/RestaurantesBackend/alchify/database/repository.py:106` construye una fecha local con `tzinfo=ZoneInfo(...)` sin validar si existe o si tiene dos equivalencias. `_a_hora_fin`, línea 122, añade la duración en hora local. `reservations/management_service.py:350` y `:520` hacen la misma suma local.

Reproducción con los métodos reales del repositorio, duración de 60 minutos y Madrid:

| Entrada local | Resultado |
| --- | --- |
| 28/03/2027 02:30 | Hora inexistente; al convertir UTC → Madrid pasa a las 03:30. La suma local de 60 minutos produce inicio y fin equivalentes al mismo instante. |
| 25/10/2026 02:30 | Hora repetida; se elige `fold=0` silenciosamente. El fin a las 03:30 queda 120 minutos después en UTC. |

La regla nueva de antelación ya usa UTC para avances y comparaciones y evita ofrecer la segunda aparición de una hora repetida como alternativa. Eso no corrige la aritmética general del fin de reserva.

Corrección propuesta: validar existencia y ambigüedad de la entrada, definir cómo seleccionar la aparición de una hora repetida y sumar duraciones transcurridas en UTC. Convertir después el resultado para su presentación. Probar también intervalos que empiecen antes de la transición y la crucen.

### 7. Las fechas de calendario pueden retroceder un día al pasar por JavaScript Date

Prioridad media; reproducido con el parser `pg` instalado y las funciones reales.

`AlchifyAdministrador/src/server/billing.ts:4` aplica `toISOString().slice(0, 10)` a los valores `Date`. El parser de PostgreSQL `DATE` de `pg` los interpreta como medianoche del proceso. Si el proceso está en Madrid:

```text
DATE original: 2026-10-01
Date recibido: 2026-09-30T22:00:00.000Z
dateOnly:      2026-09-30
```

En un proceso UTC este caso conserva el día. Afecta a las fechas de suscripción si el administrador se ejecuta en una zona adelantada a UTC, por ejemplo en desarrollo. `data.ts:388` también convierte `starts_on` a ISO como si fuera un instante.

Corrección propuesta: transportar `DATE` como `YYYY-MM-DD` y conservar su semántica de calendario en el parser/SQL y en la interfaz. El formateador UTC de la fecha de ciclo en `consumo/page.tsx:7` es apropiado para una fecha de calendario y no es el origen del desfase de horas en llamadas.

### 8. Los logs legibles mezclan horas locales y UTC

Prioridad baja para diagnóstico, pero relevante al investigar incidentes.

`Restaurantes/RestaurantesBackend/alchify/telephony/logger.py:10` formatea la hora local; el formato aplicado en la línea 70 solo conserva `HH:MM:SS`. `telephony/live.py:703` hace lo mismo en transcripciones. Esos textos se persisten en el historial. Los diagnósticos estructurados, en cambio, incluyen ISO UTC.

Corrección propuesta: registrar nuevos eventos técnicos con ISO UTC y zona explícita; mantener una presentación local separada cuando ayude al operador. Los logs históricos que solo guardan una hora no siempre admiten una conversión segura, especialmente durante horas repetidas.

## Política uniforme propuesta

| Dato | Persistencia / transporte | Regla de negocio / presentación |
| --- | --- | --- |
| Instante de llamada, creación, cambio, notificación o reserva | `TIMESTAMPTZ`; `datetime` consciente en UTC; ISO 8601 `Z` en API | Mostrar en zona del dispositivo. |
| Duración, antelación, caducidad | Diferencia o avance entre instantes UTC | Minutos/segundos transcurridos. |
| Día de servicio, «hoy» del restaurante, apertura semanal | `DATE`, `TIME`, zona IANA del restaurante | Calcular en la zona del restaurante; convertir a UTC al obtener instantes. |
| Alta de suscripción, fecha de cambio de divisa | `DATE`; cadena `YYYY-MM-DD` | Conservar el día, sin conversión de zona. |
| Periodos de negocio | Límites explícitos UTC para consultas | Determinar primero la zona del restaurante o del acuerdo. |
| Entrada de reserva con `fecha`/`hora` | Contrato local actual, convertido a un instante con zona | Si la interfaz muestra zona del dispositivo, convertirla al contrato antes de enviar. |

No hace falta cambiar los tipos actuales de las 72 columnas de instantes ni desplazar sus valores dos horas. La configuración de zona de PostgreSQL cambia la salida y conversiones implícitas, no reescribe los `TIMESTAMPTZ` almacenados.

## Orden de corrección y verificación

1. Corregir el render del administrador mediante un componente de fechas del dispositivo y probar render inicial/hidratación con servidor UTC y navegador Madrid/Nueva York.
2. Uniformar límites de consumo y contadores; probar medianoche y frontera mensual, varios restaurantes y pools. Conservar la política informativa de facturación.
3. Centralizar conversiones de instantes UTC y fechas locales, quitar Madrid de las operaciones de calendario de la aplicación y corregir los relojes del gestor textual y CoverManager.
4. Validar horas inexistentes/repetidas, duración real y serialización uniforme. Probar reserva → API → edición sin desplazamientos.
5. Adaptar las consultas dependientes de la zona SQL antes de fijar UTC en las conexiones y actualizar `compose.yaml:5` y la recomendación de `docs/cloud-run.md:102`. Un cambio global de producción sería una operación posterior expresamente solicitada.

Una corrección de código sin cambiar tipos no requiere por sí sola una nueva migración Alembic. Si finalmente se modifica el esquema, mantener la autoridad del backend, actualizar el head esperado y respetar el orden de despliegue.

## Comprobaciones ejecutadas

| Comando / comprobación | Resultado |
| --- | --- |
| Backend: `venv/Scripts/python.exe -m pytest -q tests/test_validators_timezone.py tests/test_min_booking_notice.py tests/test_covermanager_provider.py` | 239 pruebas pasadas. |
| Aplicación: `npm test -- tests/dates.test.ts` | 5 pruebas pasadas. |
| Administrador: `npm test -- src/server/billing.test.ts` | 4 pruebas pasadas. |
| Backend: `venv/Scripts/python.exe -m alembic heads` | Un head, coincidente con producción y configuración. |
| Cloud SQL: tipos temporales, zona de sesión, configuración de base, zonas de restaurantes y una muestra temporal | Lecturas completadas en transacción de solo lectura. |
| Reproducciones de render, parser DATE, ciclo mensual, fechas relativas y DST | Resultados descritos arriba; funciones reales, sin escrituras SQL. |

Las pruebas existentes pasan, pero eso no descarta los defectos reproducidos. No se ejecutaron las suites completas, lint, typecheck, build/export ni pruebas de integración destructivas: no se ha cambiado código de ejecución en esta auditoría.

No se afirma que todo el histórico tenga una semántica correcta solo porque sus columnas tengan el tipo correcto. Verificar posibles desplazamientos antiguos requeriría contrastar registros concretos con fuentes externas; esta revisión no encontró una justificación para transformar masivamente datos.
