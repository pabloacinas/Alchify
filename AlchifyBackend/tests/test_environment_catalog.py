import ast
import importlib.util
import json
import os
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

from alchify.environment_catalog import CATALOG, complete_environment


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'AlchifyBackend/alchify/config.py'


def config_values(values):
    """Evaluate actual Config without reading the developer's .env or secrets."""
    dotenv = ModuleType('dotenv')
    dotenv.load_dotenv = lambda *args, **kwargs: None
    with patch.dict(os.environ, values, clear=True), patch.dict(sys.modules, {'dotenv': dotenv, 'private_secrets': None}):
        spec = importlib.util.spec_from_file_location('isolated_catalog_config', CONFIG)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return {key: value for key, value in vars(module.Config).items() if key.isupper()}


def test_catalog_covers_every_runtime_config_setting_and_matches_administrator():
    tree = ast.parse(CONFIG.read_text(encoding='utf-8'))
    names = {node.args[0].value for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id in {'_setting', '_integer', '_boolean'}
             and node.args and isinstance(node.args[0], ast.Constant)}
    names.add('ASSISTANT_MAX_PARTY_SIZE')
    names.remove('PORT')  # Reserved and supplied by Cloud Run.
    assert names <= {item['name'] for item in CATALOG}
    admin = json.loads((ROOT / 'AlchifyAdministrador/src/lib/environment-catalog.json').read_text(encoding='utf-8'))
    assert admin == CATALOG


def test_completing_production_settings_preserves_effective_config_and_is_idempotent():
    for restaurant in ['alchi-burger', 'caprichos-oviedo', 'caprichos-salinas']:
        for overrides in [{}, {'ASSISTANT_MAX_PARTY_SIZE': ''}, {'ASSISTANT_MAX_PARTY_SIZE': '0'},
                          {'MESSAGE_MODEL': 'sms', 'GCP_LOCATION': 'different-region'},
                          {'TWILIO_VOICE_REGION': 'ie1', 'TWILIO_VOICE_API_KEY_SECRET': 'existing-secret'}]:
            values = {'APP_ENV': 'production', 'RESTAURANT_ID': restaurant,
                      'TWILIO_ACCOUNT_SID': 'existing-account', 'RESTAURANT_CONTACT_EMAIL': 'contact@example.com',
                      'RESERVATION_DURATION_HOURS': '2', 'CALL_TRANSFER_ENABLED': 'false',
                      'TWILIO_TRANSFER_PHONE_NUMBER': '', 'TRANSFER_CALLER_ID': '', **overrides}
            completed = complete_environment(values)
            assert config_values(values) == config_values(completed)
            assert all(completed[name] == value for name, value in values.items())
            assert complete_environment(completed) == completed
            assert completed['ALCHIFY_CLOUD_RUN_MEMORY_GIB'] == ('0.5' if restaurant == 'alchi-burger' else '1')
