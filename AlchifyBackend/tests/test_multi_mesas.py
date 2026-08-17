from datetime import datetime, timedelta

from sqlalchemy import delete

from alchify.config import Config
from alchify.database.models import Mesa
from alchify.reservations import GestorReservas


def proximo_dia_abierto():
    hoy = datetime.now()
    for dias in range(1, 15):
        futuro = hoy + timedelta(days=dias)
        if futuro.weekday() not in (0, 1):
            return futuro.strftime("%Y-%m-%d"), futuro.strftime("%d/%m/%Y")
    raise RuntimeError("No se encontró un día abierto")


def test_combinacion_9_personas(repository, db_session):
    fecha_iso, _ = proximo_dia_abierto()

    combo = repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "14:00", 9, ubicacion_id="1"
    )

    assert sorted(mesa["capacidad"] for mesa in combo) == [2, 4, 4]


def _configurar_mesas(db_session, capacidades_comedor, capacidades_terraza=()):
    db_session.execute(delete(Mesa))
    db_session.add_all(
        [Mesa(capacidad=capacidad, ubicacion_id="1") for capacidad in capacidades_comedor]
        + [Mesa(capacidad=capacidad, ubicacion_id="2") for capacidad in capacidades_terraza]
    )
    db_session.commit()


def test_elige_mesa_exacta(repository, db_session):
    fecha_iso, _ = proximo_dia_abierto()
    _configurar_mesas(db_session, [2, 4])

    combinacion = repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "14:00", 2, ubicacion_id="1"
    )
    assert len(combinacion) == 1
    assert combinacion[0]["capacidad"] == 2


def test_elige_menor_exceso_y_desempata_por_menos_mesas(repository, db_session):
    fecha_iso, _ = proximo_dia_abierto()
    _configurar_mesas(db_session, [3, 3, 5])

    menor_exceso = repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "14:00", 4, ubicacion_id="1"
    )
    assert [mesa["capacidad"] for mesa in menor_exceso] == [5]

    _configurar_mesas(db_session, [2, 2, 4])
    empate = repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "15:00", 4, ubicacion_id="1"
    )

    assert [mesa["capacidad"] for mesa in empate] == [4]


def test_no_mezcla_ubicaciones_al_buscar_mesas(repository, db_session):
    fecha_iso, _ = proximo_dia_abierto()
    _configurar_mesas(db_session, [2], [4])

    assert repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "14:00", 3, ubicacion_id="1"
    ) == []
    assert [mesa["capacidad"] for mesa in repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "14:00", 3, ubicacion_id="2"
    )] == [4]


def test_sin_capacidad_devuelve_vacio(repository, db_session):
    fecha_iso, _ = proximo_dia_abierto()

    assert repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "14:00", 100
    ) == []


def test_crear_reserva_con_varias_mesas_bloquea_franja(repository, db_session):
    fecha_iso, _ = proximo_dia_abierto()

    reserva = repository.crear_reserva_confirmada(
        fecha_iso, "14:00", 13, "Grupo Grande", "600000001", "100001", ubicacion_id="1"
    )

    assert reserva["ok"] is True
    assert len(reserva["mesa_ids"]) == 4
    assert repository.encontrar_combinacion_mesas_disponibles(
        fecha_iso, "14:00", 17, ubicacion_id="1"
    ) == []


def test_huecos_alternativos_con_multi_mesa(repository, db_session):
    fecha_iso, _ = proximo_dia_abierto()

    reserva = repository.crear_reserva_confirmada(
        fecha_iso, "14:00", 25, "Grupo Grande", "600000002", "100002", ubicacion_id="1"
    )

    assert reserva["ok"] is True
    assert "15:00" in repository.buscar_huecos_alternativos(
        fecha_iso, "14:00", 15, ubicacion_id="1"
    )


def test_flujo_gestor_reservas_confirma_con_varias_mesas(repository, db_session, monkeypatch):
    _, fecha_humana = proximo_dia_abierto()
    monkeypatch.setattr(Config, "WHATSAPP_ENABLED", False)
    monkeypatch.setattr(Config, "SMS_ENABLED", False)

    gestor = GestorReservas(llm_client=None)
    gestor.servicio.db = repository

    gestor.procesar_turno("quiero reservar")
    gestor.procesar_turno(fecha_humana)
    gestor.procesar_turno("14:00")
    gestor.procesar_turno("para 9")
    gestor.procesar_turno("en comedor")
    gestor.procesar_turno("Pablo")
    respuesta = gestor.procesar_turno("612345678")

    assert "revisa tus datos" in respuesta.lower()
    respuesta_confirmacion = gestor.procesar_turno("sí, son correctos")
    assert "confirmada" in respuesta_confirmacion.lower()
