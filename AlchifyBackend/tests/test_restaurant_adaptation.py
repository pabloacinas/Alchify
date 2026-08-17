"""Prueba de que los valores del restaurante no están embebidos en el núcleo."""

import os
import tempfile
import unittest
from unittest.mock import patch

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt
from alchify.database.db_manager import DBManager
import alchify.database.db_manager as database_module
import alchify.reservations.validators as validators
import alchify.core.prompts as prompts_module


class TestRestaurantAdaptation(unittest.TestCase):
    def test_cambiar_configuracion_actualiza_prompt_validadores_y_base_limpia(self):
        ubicaciones = ({"id": "sala", "nombre": "Sala principal"},)
        with tempfile.TemporaryDirectory() as temp_dir, patch.object(database_module, "LOCATIONS", ubicaciones), patch.object(validators, "LOCATIONS", ubicaciones), patch.object(prompts_module, "LOCATIONS", ubicaciones), patch.object(prompts_module, "RESTAURANT_NAME", "Restaurante de prueba"), patch.object(prompts_module, "ASSISTANT_NAME", "Ada"):
            database = DBManager(os.path.join(temp_dir, "restaurant.db"), Config.SCHEMA_SQL_PATH)
            with database._get_connection() as connection:
                rows = connection.execute("SELECT id, nombre FROM ubicaciones").fetchall()
            self.assertEqual(rows, [("sala", "Sala principal")])
            self.assertEqual(validators.normalizar_ubicacion("Sala principal"), ubicaciones[0])
            self.assertIn("Restaurante de prueba", crear_system_prompt("carta", "horario"))
            self.assertIn("Sala principal", crear_system_prompt("carta", "horario"))
            database.close()


if __name__ == "__main__":
    unittest.main()
