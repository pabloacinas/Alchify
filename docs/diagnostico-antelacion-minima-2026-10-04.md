# Diagnóstico de antelación mínima de reservas automáticas

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

Fecha: 4 de octubre de 2026.

La política de `MIN_BOOKING_NOTICE_MINUTES` bloquea las confirmaciones
automáticas cercanas y conserva las comprobaciones habituales de inventario.
Las pruebas exigentes detectaron fallos de conversación y de tiempo que se
han corregido. No se necesita que el restaurante revise cada reserva ni se
añaden reservas pendientes por este bloqueo.

## Entorno y alcance

- Backend Python del repositorio y PostgreSQL 18.3 real, en un clúster local
  temporal exclusivo para pruebas. Instalación limpia con Alembic hasta la
  revisión actual `e4a7b8c9d0e1`.
- Reloj fijo y sustituible para reproducir límites, retrasos y cambios de día.
- Inventario real en PostgreSQL para asignaciones, duración, combinaciones,
  zonas, notificaciones, concurrencia y esperas por bloqueos de mesas.
- Herramientas y estados reales de voz y WhatsApp; respuestas del proveedor
  externo simuladas. Sin llamadas a Twilio, conversaciones pagadas de Gemini
  ni escrituras en producción.
- Administrador comprobado mediante validación, tests, tipos, lint y build.
  Compose comprobado mediante lectura y validación del YAML, sin levantar
  contenedores.

## Resultados finales de verificación

| Comando | Resultado |
| --- | --- |
| Backend: `python -m pytest -q tests/test_min_booking_notice.py tests/test_min_booking_notice_postgresql.py --tb=short` | 249 pruebas pasadas: 232 con reloj/inventario/proveedor simulados y 17 con PostgreSQL real; una advertencia de dependencia. |
| Backend: `python -m pytest -q -rs --tb=short` | 743 pruebas pasadas, 6 omitidas, 2 advertencias; 56,15 segundos. |
| Administrador: `npm run lint` | Correcto. |
| Administrador: `npm run typecheck` | Correcto. |
| Administrador: `npm test` | 74 pruebas pasadas en 13 archivos. |
| Administrador: `npm run build` | Correcto; advertencia existente sobre `preferredRegion`. |
| `git diff --check` | Correcto. |

Los comandos Python se ejecutaron con `venv/Scripts/python.exe` desde
`Restaurantes/RestaurantesBackend`, con `TEST_DATABASE_URL` y `DATABASE_URL` apuntando
exclusivamente a `alchify_notice_test` en el clúster temporal. Los comandos
del administrador se ejecutaron desde `AlchifyAdministrador`.

Las seis omisiones corresponden a pruebas externas que requieren
`RUN_EXTERNAL_TESTS=1` y Gemini. No se omitieron pruebas por falta de
PostgreSQL. Las advertencias del backend son las deprecaciones existentes
de `httpx` en Starlette TestClient y de `audioop`; no son fallos del control.

El clúster temporal se detuvo y eliminó al terminar las pruebas. Los tests
específicos permanecen en el repositorio para detectar regresiones futuras.

## Situaciones comprobadas

| Situación | Resultado verificado |
| --- | --- |
| Variable ausente, vacía o `0` | Restricción desactivada; conserva el flujo anterior. |
| Negativos, decimales, texto, notación científica y valores no numéricos | Backend y administrador los rechazan. |
| A las 14:00, mínimo 60, llegada 14:30 | Bloqueo con motivo `antelacion_insuficiente`; no se crea reserva, asignación ni comprobante. |
| Llegada 15:00 y 15:30 | La igualdad del límite está permitida; la disponibilidad habitual sigue decidiendo. |
| Antes/después del límite por un microsegundo | Comparación correcta de instantes, sin redondear el margen hacia abajo. |
| Matriz de seis mínimos y siete posiciones respecto al límite, en cuatro zonas horarias | 168 combinaciones: Madrid, Nueva York, Kiritimati y UTC. |
| Cocina cerrada y lunes cerrado | No se anuncian alternativas sin disponibilidad válida. |
| Comedor ocupado y terraza libre | Se conserva la zona solicitada; no se ofrece otra zona por accidente. |
| Grupo que necesita juntar mesas | Solo se ofrece y confirma cuando la combinación existente tiene capacidad. |
| Comida de 150 minutos registrada | Se respeta toda la duración; no se considera libre la mesa antes de su fin. |
| Última mesa ocupada por otra reserva después de ofrecerla | La confirmación vuelve a comprobar el inventario y no duplica la asignación. |
| Tres rondas de 12 clientes simultáneos, mezclando voz y WhatsApp | En cada ronda, seis peticiones cercanas bloqueadas y una sola confirmación entre los otros seis clientes que compiten por la misma mesa. |
| Consulta, conversación o coordinación de escritura que cruza el límite | Se conserva el motivo de antelación y se actualizan las alternativas. |
| Espera real por el bloqueo PostgreSQL de una mesa, al crear y modificar | Se comprueba el reloj después de obtener el bloqueo; no se escribe la operación que ha dejado de cumplir el mínimo. |
| Propuesta válida, seguida de una corrección a una hora bloqueada | La propuesta anterior se invalida; ni siquiera su identificador explícito permite confirmarla. |
| Cliente acepta una alternativa | Se continúa con la confirmación habitual, sin crear una segunda reserva al recuperar una modificación. |
| Insistencia, rechazo o ausencia de alternativas | La insistencia no crea una reserva ni permite saltar el control. |
| Transferencia aceptada, rechazada o deshabilitada | Se mantiene el requisito de consentimiento en un turno posterior y la disponibilidad de transferencia. |
| WhatsApp | Alternativas verificadas y contacto directo; no autoriza transferencia de llamada. |
| Cambio de fecha conservando la misma hora | También se aplica el mínimo; la exención requiere conservar fecha y hora. |
| Modificación que conserva la llegada | Mantiene las reglas anteriores; no se bloquea por antelación. |
| API autenticada del personal con la restricción activada | Puede crear reservas cercanas. |
| Cambio de día y cambios de horario de verano/invierno | Cálculo por instantes; no ofrece una hora repetida que el contrato interpretaría como un instante anterior. |
| Proveedor externo con timeout o que exige acción adicional | No inventa alternativas disponibles ni confirma automáticamente. |
| Modo integrado | Las alternativas las decide el proveedor, sin consultar el inventario local. |
| Modo básico | Mantiene su flujo de confirmación por el restaurante. |

## Fallos encontrados y corregidos

| Hallazgo | Corrección |
| --- | --- |
| Una propuesta anterior podía confirmarse después de corregirla a una hora bloqueada. | Invalidación explícita de la propuesta anterior, en consultas y preparación, tanto para nuevas reservas como para modificaciones. |
| El margen podía caducar durante trabajo previo o esperando una mesa bloqueada. | Comprobación adicional después del trabajo previo y, en el motor local, dentro de la operación de asignación antes de escribir. |
| Una consulta lenta podía devolver una opción que ya no cumplía el mínimo. | Comprobación al terminar la consulta y descarte de candidatas caducadas. |
| La coordinación de una escritura integrada podía retrasar el envío hasta incumplir el margen. | Comprobación inmediatamente antes de llamar al proveedor; la operación bloqueada se registra como fallida, sin reserva externa. |
| WhatsApp podía perder la zona elegida al corregir una modificación bloqueada. | Conservación de la zona en el borrador con la clave que consume el flujo. |
| En la hora repetida de otoño podía ofrecerse una alternativa que volvía a bloquearse al interpretarla. | Se omiten instantes que no se pueden representar inequívocamente con el contrato actual fecha/hora. |
| La firma antigua de modificación con `datetime` podía confundir personas con el código. | Lectura de argumentos compatible con ambas firmas. |
| Compose no propagaba la nueva variable al contenedor. | Propagación con valor por defecto `0`. |

## Diagnóstico sobre la ocupación física

El caso que motivó la funcionalidad queda protegido **dentro de la ventana**:
aunque la agenda muestre una mesa libre, el bot no confirma una llegada que
incumpla el mínimo. Ofrece únicamente otras horas comprobadas o el contacto
con el restaurante según el canal y la configuración de transferencia.

La medida no informa de clientes sin reserva ni de sobremesas que no estén
reflejadas en el sistema. Las pruebas documentan este límite: con el mismo
inventario conocido, la aplicación no puede distinguir una sala vacía de una
sala ocupada por clientes sin reserva. Fuera de la ventana vuelve a decidir
la agenda habitual. Por tanto, reduce el riesgo de reservas inmediatas, pero
no garantiza por sí sola la disponibilidad física futura.

La protección mantiene un funcionamiento sencillo: configurar los minutos
por restaurante y dejar actuar al bot. No obliga al gerente a comprobar cada
reserva. La elección del mínimo debe tener en cuenta la duración de las
comidas y las sobremesas habituales del restaurante.

Los tests de conversación verifican herramientas, estados, instrucciones y
efectos; no sustituyen una prueba de comprensión de audio y conversación con
Gemini Live real. Tampoco se ha validado un proveedor externo real.

## Activación

La implementación sigue desactivada por defecto. No se ha desplegado,
activado en producción ni modificado datos de ningún restaurante. La
activación posterior consiste en guardar los minutos en el flujo habitual
del administrador. No hay migraciones nuevas ni cambios en la API pública o
la aplicación del personal.
