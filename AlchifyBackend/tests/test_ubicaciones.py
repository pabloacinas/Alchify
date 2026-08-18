from datetime import datetime, timedelta

from sqlalchemy import select

from alchify.database.models import Mesa, Reserva, ReservaMesa
from alchify.reservations import GestorReservas


def proximo_dia_abierto():
    hoy = datetime.now()
    for dias in range(1, 15):
        futuro = hoy + timedelta(days=dias)
        if futuro.weekday() not in (0, 1):
            return futuro.strftime("%d/%m/%Y")
    raise RuntimeError("No se encontró un día abierto")


def test_cambio_ubicacion_al_modificar(repository, db_session):
    fecha = proximo_dia_abierto()
    fecha_iso = datetime.strptime(fecha, "%d/%m/%Y").strftime("%Y-%m-%d")

    reserva = repository.crear_reserva_confirmada(
        fecha_iso, "14:00", 2, "Test1", "612345678", "111111", ubicacion_id="1"
    )
    assert reserva["ok"] is True

    resultado = repository.modificar_reserva_confirmada(
        reserva["reserva_id"], fecha_iso, "14:00", 2, "222222", nueva_ubicacion="2"
    )
    assert resultado["ok"] is True

    persistida = db_session.execute(
        select(Reserva).where(Reserva.id == reserva["reserva_id"])
    ).scalar_one()
    assert persistida.ubicacion_id == "2"
    assert persistida.codigo_confirmacion == "222222"

    mesas_asignadas = set(
        db_session.execute(
            select(ReservaMesa.mesa_id).where(
                ReservaMesa.reserva_id == reserva["reserva_id"]
            )
        ).scalars()
    )
    mesas_terraza = set(
        db_session.execute(select(Mesa.id).where(Mesa.ubicacion_id == "2")).scalars()
    )
    assert mesas_asignadas & mesas_terraza


def test_alternativa_cross_ubicacion(repository, db_session, monkeypatch):
    fecha = proximo_dia_abierto()
    monkeypatch.setattr("alchify.config.Config.WHATSAPP_ENABLED", False)

    fecha_iso = datetime.strptime(fecha, "%d/%m/%Y").strftime("%Y-%m-%d")
    ocupacion = repository.crear_reserva_confirmada(
        fecha_iso, "14:00", 30, "Fake", "600000000", "000001", ubicacion_id="1"
    )
    assert ocupacion["ok"] is True

    gestor = GestorReservas(llm_client=None)
    gestor.servicio.db = repository
    gestor.procesar_turno("quiero reservar")
    gestor.procesar_turno(fecha)
    gestor.procesar_turno("14:00")
    gestor.procesar_turno("para 2")
    gestor.procesar_turno("en comedor")

    assert gestor.estado == "OFRECIENDO_ALTERNATIVAS"
    assert len(gestor.alternativas) == 1
    assert "Terraza" in gestor.alternativas[0]


def test_lleno_total_busca_huecos_siguientes(repository, db_session):
    fecha = proximo_dia_abierto()
    fecha_iso = datetime.strptime(fecha, "%d/%m/%Y").strftime("%Y-%m-%d")

    assert repository.crear_reserva_confirmada(
        fecha_iso, "14:00", 30, "Fake1", "600000000", "000002", ubicacion_id="1"
    )["ok"]
    assert repository.crear_reserva_confirmada(
        fecha_iso, "14:00", 20, "Fake2", "600000001", "000003", ubicacion_id="2"
    )["ok"]

    gestor = GestorReservas(llm_client=None)
    gestor.servicio.db = repository
    gestor.procesar_turno("quiero reservar")
    gestor.procesar_turno(fecha)
    gestor.procesar_turno("14:00")
    gestor.procesar_turno("para 2")
    gestor.procesar_turno("en comedor")

    assert gestor.estado == "OFRECIENDO_ALTERNATIVAS"
    assert all("14:00" not in alternativa for alternativa in gestor.alternativas)
