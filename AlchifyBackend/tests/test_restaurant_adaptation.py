from sqlalchemy import delete, select

from alchify.core.prompts import crear_system_prompt
from alchify.database.models import Mesa, Ubicacion
from alchify.database.seed import seed_database
import alchify.database.seed as seed_module
import alchify.core.prompts as prompts_module
import alchify.reservations.validators as validators


def test_cambiar_configuracion_actualiza_prompt_validadores_y_seed(
    db_session, monkeypatch
):
    ubicaciones = ({"id": "sala", "nombre": "Sala principal"},)
    mesas = ({"id": 101, "ubicacion_id": "sala", "capacidad": 4},)

    monkeypatch.setattr(seed_module, "LOCATIONS", ubicaciones)
    monkeypatch.setattr(seed_module, "TABLES", mesas)
    monkeypatch.setattr(validators, "LOCATIONS", ubicaciones)
    monkeypatch.setattr(prompts_module, "LOCATIONS", ubicaciones)
    monkeypatch.setattr(prompts_module, "RESTAURANT_NAME", "Restaurante de prueba")
    monkeypatch.setattr(prompts_module, "ASSISTANT_NAME", "Ada")

    db_session.execute(delete(Mesa))
    db_session.execute(delete(Ubicacion))
    seed_database(session_context=db_session)
    db_session.commit()

    rows = db_session.execute(
        select(Ubicacion.id, Ubicacion.nombre)
    ).all()
    assert rows == [("sala", "Sala principal")]
    assert validators.normalizar_ubicacion("Sala principal") == ubicaciones[0]
    assert "Restaurante de prueba" in crear_system_prompt("carta", "horario")
    assert "Sala principal" in crear_system_prompt("carta", "horario")
