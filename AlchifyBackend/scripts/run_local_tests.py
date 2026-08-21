"""Ejecuta la batería local, determinista y sin llamadas a servicios externos."""

import sys
import os
from pathlib import Path

import pytest

BACKEND_ROOT = str(Path(__file__).resolve().parent.parent)
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)


LOCAL_TESTS = [
    "tests/test_horarios.py",
    "tests/test_multi_mesas.py",
    "tests/test_ubicaciones.py",
    "tests/test_live_audio.py",
    "tests/test_live_orchestrator.py",
    "tests/test_live_session.py",
    "tests/test_live_exhaustive_real.py",
    "tests/test_live_reservas.py",
    "tests/test_integracion.py",
    "tests/test_telefonia_live.py",
    "tests/test_telefonia_transfer.py",
    "tests/test_telefonia_server_voice.py",
    "tests/test_live_transfer_tool.py",
    "tests/test_restaurant_adaptation.py",
    "tests/test_live_reservation_confirmation.py",
]

if os.getenv("TEST_DATABASE_URL"):
    LOCAL_TESTS.extend(
        ["tests/test_reservas.py", "tests/test_postgresql_migration.py"]
    )


if __name__ == "__main__":
    sys.exit(pytest.main(["-q", *LOCAL_TESTS]))
