from dataclasses import replace

from alchify.core.prompts import crear_system_prompt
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
