"""Ejecuta la batería local, determinista y sin llamadas a servicios externos."""

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = str(Path(__file__).resolve().parent.parent)
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)


LOCAL_MODULES = (
    "tests.test_horarios", "tests.test_reservas", "tests.test_multi_mesas",
    "tests.test_ubicaciones", "tests.test_live_audio", "tests.test_live_orchestrator",
    "tests.test_live_session", "tests.test_live_reservas", "tests.test_integracion",
    "tests.test_telefonia_live", "tests.test_restaurant_adaptation",
)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromNames(LOCAL_MODULES)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful())
