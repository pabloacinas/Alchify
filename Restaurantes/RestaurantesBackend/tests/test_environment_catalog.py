import ast
import importlib.util
import json
import os
import sys
import pytest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

from alchify.environment_catalog import CATALOG, complete_environment


ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / 'Restaurantes/RestaurantesBackend/alchify/config.py'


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
    names.add('MIN_BOOKING_NOTICE_MINUTES')
    names.remove('PORT')  # Reserved and supplied by Cloud Run.
    assert names <= {item['name'] for item in CATALOG}
    admin = json.loads((ROOT / 'AlchifyAdministrador/src/lib/environment-catalog.json').read_text(encoding='utf-8'))
    assert admin == CATALOG


def test_completing_production_settings_preserves_effective_config_and_is_idempotent():
    for restaurant in ['alchi-burger', 'caprichos-oviedo', 'caprichos-salinas']:
        for overrides in [{}, {'ASSISTANT_MAX_PARTY_SIZE': ''}, {'ASSISTANT_MAX_PARTY_SIZE': '0'},
                          {'MIN_BOOKING_NOTICE_MINUTES': ''}, {'MIN_BOOKING_NOTICE_MINUTES': '0'},
                          {'MIN_BOOKING_NOTICE_MINUTES': '60'},
                          {'MESSAGE_CHANNEL': 'sms', 'GCP_LOCATION': 'different-region'},
                          {'TWILIO_VOICE_REGION': 'ie1', 'TWILIO_VOICE_API_KEY_SECRET': 'existing-secret'}]:
            values = {'APP_ENV': 'production', 'RESTAURANT_ID': restaurant,
                      'TWILIO_ACCOUNT_SID': 'existing-account', 'RESTAURANT_CONTACT_EMAIL': 'contact@example.com',
                      'CALL_TRANSFER_ENABLED': 'false',
                      'TWILIO_TRANSFER_PHONE_NUMBER': '', 'TRANSFER_CALLER_ID': '', **overrides}
            completed = complete_environment(values)
            assert config_values(values) == config_values(completed)
            assert all(completed[name] == value for name, value in values.items())
            assert complete_environment(completed) == completed
            assert completed['ALCHIFY_CLOUD_RUN_MEMORY_GIB'] == ('0.5' if restaurant == 'alchi-burger' else '1')


def test_cleanup_preserves_optional_credentials_and_legacy_channel():
    values = {'RESTAURANT_ID': 'alchi-burger', 'APP_ENV': 'production', 'MESSAGE_CHANNEL': '', 'MESSAGE_MODEL': 'sms', 'MAX_PARTY_SIZE': '40', 'MAX_MENSAJES_HISTORIAL': '20', 'RESERVATION_DURATION_HOURS': '2', 'DATABASE_URL': '', 'AUDIO_OUTPUT_DEVICE': '', 'RESTAURANT_ASSETS_DIR': '', 'TELEFONIA_PORT': '5050', 'EXPO_ACCESS_TOKEN': '', 'TWILIO_VOICE_ACCOUNT_SID': ''}
    completed = complete_environment(values)
    assert completed['MESSAGE_CHANNEL'] == 'sms'
    assert not set(values).intersection({'MESSAGE_MODEL', 'MAX_PARTY_SIZE', 'MAX_MENSAJES_HISTORIAL', 'RESERVATION_DURATION_HOURS', 'DATABASE_URL', 'AUDIO_OUTPUT_DEVICE', 'RESTAURANT_ASSETS_DIR', 'TELEFONIA_PORT', 'EXPO_ACCESS_TOKEN', 'TWILIO_VOICE_ACCOUNT_SID'}).intersection(completed)
    assert complete_environment(completed) == completed
    preserved = complete_environment({**values, 'EXPO_ACCESS_TOKEN': 'secret', 'TWILIO_VOICE_ACCOUNT_SID': 'specific-account'})
    assert preserved['EXPO_ACCESS_TOKEN'] == 'secret'
    assert preserved['TWILIO_VOICE_ACCOUNT_SID'] == 'specific-account'
    assert all(item['label'] and item['description'] and item['group'] for item in CATALOG)


@pytest.mark.parametrize("mode", ["complete", "integrated", " COMPLETE "])
def test_supported_modes_preserve_the_explicit_confirmation_policy(mode):
    for confirmation in ("true", "false"):
        env = complete_environment({"ALCHIFY_MODE": mode, "RESTAURANT_ID": "test", "RESERVATIONS_REQUIRE_CONFIRMATION": confirmation})
        assert env["ALCHIFY_MODE"] == mode
        assert env["RESERVATIONS_REQUIRE_CONFIRMATION"] == confirmation
        assert complete_environment(env) == env


@pytest.mark.parametrize("mode", ["basic", "unknown", "", " BASIC "])
def test_unsupported_modes_are_rejected_instead_of_converted(mode):
    with pytest.raises(ValueError, match="ALCHIFY_MODE debe ser 'complete' o 'integrated'"):
        complete_environment({"ALCHIFY_MODE": mode, "RESTAURANT_ID": "test"})


def test_confirmation_setting_uses_english_name_and_reservation_group():
    item = next(item for item in CATALOG if item['name'] == 'RESERVATIONS_REQUIRE_CONFIRMATION')
    assert item['group'] == 'Restaurante y reservas'
    assert item['defaultValue'] == 'false'
    legacy = complete_environment({'RESERVAS_REQUIEREN_CONFIRMACION': 'true'})
    assert legacy['RESERVATIONS_REQUIRE_CONFIRMATION'] == 'true'
    assert 'RESERVAS_REQUIEREN_CONFIRMACION' not in legacy
    explicit = complete_environment({'RESERVAS_REQUIEREN_CONFIRMACION': 'true', 'RESERVATIONS_REQUIRE_CONFIRMATION': 'false'})
    assert explicit['RESERVATIONS_REQUIRE_CONFIRMATION'] == 'false'
    assert config_values({'RESERVATIONS_REQUIRE_CONFIRMATION': 'true'})['RESERVATIONS_REQUIRE_CONFIRMATION'] is True


def test_retired_receipt_sid_is_removed_without_overwriting_chatbot_sid():
    old = 'TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE'
    current = 'TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT'
    completed = complete_environment({old: 'HXold', current: 'HXcurrent'})
    assert old not in completed
    assert completed[current] == 'HXcurrent'
    assert old not in config_values({old: 'HXold'})
    assert old not in {item['name'] for item in CATALOG}
    assert complete_environment({old: 'HXold'})[current] == ''
    assert complete_environment(completed) == completed
