from dataclasses import replace

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt, recordatorio_estilo_live
from alchify.restaurant.runtime import configure_restaurant, get_restaurant_config
import alchify.reservations.validators as validators


def test_cambiar_snapshot_actualiza_prompt_y_validadores_sin_tocar_codigo():
    base = get_restaurant_config()
    locations = ({"id": "sala", "nombre": "Sala principal"},)
    configure_restaurant(replace(
        base,
        name="Restaurante de prueba",
        assistant_name="Ada",
        locations=locations,
    ))

    assert validators.normalizar_ubicacion("Sala principal") == locations[0]
    prompt = crear_system_prompt()
    assert "Restaurante de prueba" in prompt
    assert "Sala principal" in prompt


def test_modo_asturiano_se_inyecta_solo_cuando_esta_activado(monkeypatch):
    monkeypatch.setattr(Config, "ALCHI_ASTURIAN_MODE", False)
    prompt_normal = crear_system_prompt()

    monkeypatch.setattr(Config, "ALCHI_ASTURIAN_MODE", True)
    prompt_asturiano = crear_system_prompt()

    assert "MODO ASTURIANU EXAGERÁU" not in prompt_normal
    assert "MODO ASTURIANU EXAGERÁU" in prompt_asturiano
    assert "Calla ho, eso tá fecho." in prompt_asturiano
    assert "RECORDATORIO FINAL DE VOZ" in recordatorio_estilo_live()
