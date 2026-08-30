# Sistema de reservas

`alchify.reservations.manager.GestorReservas` mantiene la máquina de estados conversacional. `service.py` coordina la persistencia y `validators.py` centraliza las reglas reutilizadas por Gemini Live.

La disponibilidad y la asignación de mesas se resuelven de manera concurrente
en PostgreSQL mediante `alchify.database.repository.PostgresRepository`. Las
zonas, duración base, límites y reglas horarias proceden del snapshot del
restaurante cargado desde PostgreSQL. La duración puede sobrescribirse por
servicio con `RESERVATION_DURATION_MINUTES` o con la variable histórica
`RESERVATION_DURATION_HOURS`. Los PDFs son únicamente contexto conversacional.

Una reserva requiere fecha, hora, personas, ubicación, nombre y teléfono. Toda
modificación genera un código de confirmación nuevo e invalida el anterior; las
operaciones se registran con su origen y se notifican por el canal configurado
cuando se solicita.
