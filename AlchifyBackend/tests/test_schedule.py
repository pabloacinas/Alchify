"""El horario de reservas se deriva del PDF del restaurante."""

import unittest
from datetime import datetime

from alchify.reservations.validators import validar_fecha_live
from restaurant.schedule import load_schedule


class TestSchedule(unittest.TestCase):
    def test_extracts_closed_days_and_kitchen_periods_from_pdf(self):
        schedule = load_schedule()

        self.assertEqual(schedule.closed_weekdays, frozenset({0, 1}))
        self.assertEqual(
            schedule.kitchen_periods,
            (("13:00", "15:30"), ("20:30", "23:00")),
        )

    def test_rejects_a_closed_day_before_requesting_a_time(self):
        ok, reason = validar_fecha_live("2026-08-18", ahora=datetime(2026, 8, 17, 12, 0))

        self.assertFalse(ok)
        self.assertIn("cerrado", reason)


if __name__ == "__main__":
    unittest.main()
