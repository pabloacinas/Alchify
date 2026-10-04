# Sistema de reservas

`alchify.reservations.manager.GestorReservas` mantiene la máquina de estados conversacional. `service.py` coordina la persistencia y `validators.py` centraliza las reglas reutilizadas por Gemini Live.

Voz y WhatsApp acceden al motor mediante `ReservationProvider`. Los modos
`basic` y `complete` usan `AlchifyReservationProvider`; `integrated` delega en
el provider configurado y no copia las reservas externas a `reservas` ni a
`reservas_mesas`.

En `basic` y `complete`, la disponibilidad y la asignación de mesas se
resuelven de manera concurrente en PostgreSQL mediante
`alchify.database.repository.PostgresRepository`. Sus zonas, duración base,
límites y reglas horarias proceden del snapshot del restaurante. En
`integrated`, esas reglas las devuelve el provider y el inventario local no
participa en la decisión.

En los modos locales una reserva requiere fecha, hora, personas, ubicación,
nombre y teléfono, y una modificación renueva el código. Un provider externo
puede declarar la zona opcional y conserva su referencia pública; los canales
no reinterpretan ni cambian su capitalización.

## Antelación mínima de confirmación automática

`MIN_BOOKING_NOTICE_MINUTES` es un entero no negativo configurado por
restaurante en Cloud Run, desde **Restaurante y reservas** del administrador.
Ausente, vacío o `0` desactiva la restricción. No cambia la disponibilidad ni
las reglas de mesas, zonas, combinaciones, duración o concurrencia.

En `complete` e `integrated`, voz y WhatsApp no confirman una reserva cuya
llegada sea anterior al instante actual más esos minutos. La igualdad está
permitida. Se comprueba al consultar, preparar y confirmar; también al cambiar
la fecha u hora de una reserva. Conservar ambas permite las modificaciones
habituales. Las reservas del personal y las solicitudes `basic` no están
sujetas a esta política.

El resultado `antelacion_insuficiente` no significa que el restaurante esté
lleno. El bot explica que no puede confirmar automáticamente para esa hora y
busca alternativas para el mismo día, grupo y zona desde la primera hora en
punto o media hora permitida, cada 30 minutos hasta tres horas después,
devolviendo como máximo tres opciones comprobadas. En `integrated` decide el
proveedor; no se usa el inventario local. Una alternativa nunca confirma por
sí sola una reserva y vuelve a validarse antes de escribir.

Si no hay alternativas adecuadas, el cliente las rechaza o insiste en la hora
original, voz puede ofrecer transferencia: primero se solicita la aceptación
y solo se transfiere tras la respuesta afirmativa del turno siguiente. Si la
transferencia está deshabilitada, o en WhatsApp, se indica contacto directo.
No se crean reservas pendientes ni se permite saltar el bloqueo por insistencia.

Ejemplo: con `60`, a las 14:00 una petición para las 14:30 se bloquea y se
consulta desde las 15:00. Si transcurre tiempo durante la conversación, la
primera alternativa permitida puede avanzar. Es una política conservadora
de confirmación, no una medición de la ocupación física del restaurante.

También se vuelve a comprobar el mínimo al terminar una consulta lenta y,
en el motor local, después de obtener los bloqueos de las mesas, antes de
escribir. En el modo integrado se comprueba justo antes de enviar la
operación al proveedor. Pedir una hora bloqueada invalida cualquier propuesta
anterior para evitar confirmar por error otra hora. En el cambio de horario
de otoño no se ofrecen instantes que el formato fecha/hora interpretaría
como la primera aparición de una hora repetida.

No requiere migración. Se entrega desactivada y se activa guardando la
variable en el servicio del restaurante mediante Infraestructura, con su
nueva revisión habitual. Volver a `0` recupera el comportamiento previo.

## CoverManager

`INTEGRATED_PROVIDER=covermanager` habilita el adaptador. El transporte `mock`
simula disponibilidad, creación, búsqueda, modificación y cancelación sin
credenciales y solo se admite fuera de producción. El transporte `http`
requiere `COVERMANAGER_RESTAURANT_SLUG` y `COVERMANAGER_API_KEY`.

El transporte HTTP implementa el contrato publicado, pero su activación exige
validar previamente con CoverManager los permisos de la clave, los campos
obligatorios del restaurante, la relación token/ID, estados, zonas,
notificaciones, límites e idempotencia. Hasta completar esa validación se usa
`COVERMANAGER_TRANSPORT=mock` en desarrollo.

CoverManager es la fuente de verdad y envía sus propios comprobantes. Alchify
guarda únicamente referencias externas e información de recuperación. Las
escrituras no se reintentan automáticamente: un timeout posterior al envío se
registra como resultado incierto y debe verificarse antes de repetirlo.
