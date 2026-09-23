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
