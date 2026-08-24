# Sistema de reservas

`alchify.reservations.manager.GestorReservas` mantiene la máquina de estados conversacional. `service.py` coordina la persistencia y `validators.py` centraliza las reglas reutilizadas por Gemini Live.

La disponibilidad y la asignación de mesas se resuelven de manera concurrente
en PostgreSQL mediante `alchify.database.repository.PostgresRepository`. Las
zonas, duración, límites y reglas horarias proceden del snapshot del restaurante
cargado desde PostgreSQL. Los PDFs son únicamente contexto conversacional.

Una reserva requiere fecha, hora, personas, ubicación, nombre y teléfono. Las operaciones de consulta, modificación y cancelación conservan el mismo código de confirmación y se notifican por el canal configurado.
