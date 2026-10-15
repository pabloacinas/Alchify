"""El horario de reservas se deriva del PDF del restaurante."""

import unittest
from contextlib import nullcontext
from datetime import datetime

from alchify.reservations.validators import validar_fecha_live
from alchify.database.repository import PostgresRepository
from alchify.restaurant.runtime import get_restaurant_config


class TestSchedule(unittest.TestCase):
    def test_loads_closed_days_and_kitchen_periods_from_database_snapshot(self):
        config = get_restaurant_config()
        open_days = {item.weekday for item in config.schedule_periods if item.period_type == "kitchen"}
        periods = {
            (item.start_time.strftime("%H:%M"), item.end_time.strftime("%H:%M"))
            for item in config.schedule_periods if item.period_type == "kitchen"
        }

        self.assertEqual(frozenset(set(range(7)) - open_days), frozenset({0, 1}))
        self.assertEqual(
            periods,
            {("13:00", "15:30"), ("20:30", "23:00")},
        )

    def test_rejects_a_closed_day_before_requesting_a_time(self):
        ok, reason = validar_fecha_live("2026-08-18", ahora=datetime(2026, 8, 17, 12, 0))

        self.assertFalse(ok)
        self.assertIn("cerrado", reason)

    def test_alternativas_no_salen_del_horario_de_cocina(self):
        config = get_restaurant_config()
        period = next(item for item in config.schedule_periods if item.period_type == "kitchen")
        candidate = datetime(2026, 8, 19)
        while candidate.weekday() != period.weekday:
            candidate = candidate.replace(day=candidate.day + 1)

        repository = PostgresRepository()
        repository._session_scope = lambda: nullcontext(object())
        repository._seleccionar_mesas = lambda *_args, **_kwargs: [object()]
        alternatives = repository.buscar_huecos_alternativos(
            candidate.strftime("%Y-%m-%d"),
            period.end_time.strftime("%H:%M"),
            2,
            ubicacion_id="1",
        )

        self.assertEqual(alternatives, [])


if __name__ == "__main__":
    unittest.main()
