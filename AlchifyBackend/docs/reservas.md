# Sistema de reservas

`alchify.reservations.manager.GestorReservas` mantiene la máquina de estados conversacional. `service.py` coordina la persistencia y `validators.py` centraliza las reglas reutilizadas por Gemini Live.

La disponibilidad y la asignación de mesas se resuelven en SQLite mediante `alchify.database.DBManager`. Las zonas, horarios, días de cierre, duración y límites de comensales proceden exclusivamente de `restaurant/config.py`.

Una reserva requiere fecha, hora, personas, ubicación, nombre y teléfono. Las operaciones de consulta, modificación y cancelación conservan el mismo código de confirmación y se notifican por el canal configurado.
