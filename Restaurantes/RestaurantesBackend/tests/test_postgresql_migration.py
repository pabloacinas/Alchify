from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import re
from threading import Event, Thread
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError

from alchify.config import Config
from alchify.database.engine import SessionLocal, get_db_session
from alchify.database.models import Mesa, Reserva, ReservaMesa, Ubicacion
from alchify.database.repository import PostgresRepository


MADRID = ZoneInfo("Europe/Madrid")


def futuro(hora=14, minuto=0):
    return (datetime.now(MADRID) + timedelta(days=5)).replace(
        hour=hora, minute=minuto, second=0, microsecond=0
    )


def dejar_una_mesa(db_session):
    db_session.execute(delete(Mesa))
    db_session.add(Mesa(capacidad=2, ubicacion_id="1"))
    db_session.commit()


def test_instalacion_limpia_migracion_seed_y_reserva(fresh_installation):
    repository = PostgresRepository()
    reserva = repository.crear_reserva_confirmada(
        futuro(), 2, "Instalación limpia", "600100001", "1", "810001"
    )

    assert reserva["ok"] is True
    with get_db_session() as session:
        assert session.scalar(select(func.count()).select_from(Ubicacion)) == 2
        assert session.scalar(select(func.count()).select_from(Mesa)) == 15
        assert session.scalar(select(func.count()).select_from(Reserva)) == 1
        assert session.scalar(text("SELECT version_num FROM alembic_version")) == Config.EXPECTED_SCHEMA_REVISION


def test_readiness_requires_current_alembic_revision(db_session):
    from alchify.telephony.server import _comprobar_base_de_datos

    _comprobar_base_de_datos()

    try:
        db_session.execute(text("UPDATE alembic_version SET version_num = 'stale'"))
        db_session.commit()
        with pytest.raises(RuntimeError, match="revisión del esquema"):
            _comprobar_base_de_datos()
    finally:
        db_session.execute(
            text("UPDATE alembic_version SET version_num = :revision"),
            {"revision": Config.EXPECTED_SCHEMA_REVISION},
        )
        db_session.commit()


@pytest.mark.parametrize(
    "factory",
    [
        lambda: Mesa(ubicacion_id="1", capacidad=0),
        lambda: Mesa(ubicacion_id="missing", capacidad=2),
        lambda: Mesa(ubicacion_id="1"),
    ],
    ids=["check", "foreign-key", "not-null"],
)
def test_constraints_rechazan_datos_invalidos(db_session, factory):
    db_session.add(factory())
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_unique_y_fk_de_reserva_mesa_se_aplican(db_session):
    db_session.add(Ubicacion(id="3", nombre="Comedor"))
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO reservas_mesas (reserva_id, mesa_pk, inicio, fin) "
                "VALUES (999999, 1, :inicio, :fin)"
            ),
            {"inicio": futuro(), "fin": futuro(15)},
        )
    db_session.rollback()


@pytest.mark.parametrize(
    "reserva",
    [
        lambda: Reserva(
            ubicacion_id="1", inicio=futuro(), fin=futuro(15), personas=0,
            nombre="Inválida", telefono="600100000", telefono_normalizado="600100000",
            estado="confirmada", codigo_confirmacion="800001",
        ),
        lambda: Reserva(
            ubicacion_id="1", inicio=futuro(), fin=futuro(), personas=2,
            nombre="Inválida", telefono="600100000", telefono_normalizado="600100000",
            estado="confirmada", codigo_confirmacion="800002",
        ),
        lambda: Reserva(
            ubicacion_id="1", inicio=futuro(), fin=futuro(15), personas=2,
            nombre="Inválida", telefono="600100000", telefono_normalizado="600100000",
            estado="invalida", codigo_confirmacion="800003",
        ),
        lambda: Reserva(
            ubicacion_id="1", inicio=futuro(), fin=futuro(15), personas=2,
            nombre="Inválida", telefono="600100000", telefono_normalizado="600100000",
            estado="confirmada", codigo_confirmacion="800004", tipo="invalido",
        ),
    ],
    ids=["personas", "fin-mayor-inicio", "estado", "tipo"],
)
def test_constraints_de_reserva_rechazan_datos_invalidos(db_session, reserva):
    db_session.add(reserva())
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_exclusion_postgresql_impide_solapamiento_y_permite_periodos_contiguos(
    repository, db_session
):
    dejar_una_mesa(db_session)
    inicio = futuro()

    primera = repository.crear_reserva_confirmada(
        inicio, 2, "Primera", "600100010", "1", "810010"
    )
    mesa_id = primera["mesa_pks"][0]
    solapada = Reserva(
        ubicacion_id="1",
        inicio=inicio + timedelta(minutes=30),
        fin=inicio + timedelta(minutes=90),
        personas=2,
        nombre="Solapada",
        telefono="600100011",
        telefono_normalizado="600100011",
        estado="confirmada",
        codigo_confirmacion="810011",
    )
    assert primera["ok"] is True
    db_session.add(solapada)
    db_session.flush()
    db_session.add(
        ReservaMesa(
            reserva_id=solapada.id, mesa_pk=mesa_id,
            inicio=solapada.inicio, fin=solapada.fin,
        )
    )
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert "uq_mesas_sin_solapamiento" in str(error.value)
    db_session.rollback()

    contigua = repository.crear_reserva_confirmada(
        inicio + timedelta(hours=1), 2, "Contigua", "600100012", "1", "810012"
    )
    assert contigua["ok"] is True


def test_rollback_de_modificacion_conserva_asignacion_previa(repository, db_session):
    dejar_una_mesa(db_session)
    inicio = futuro()
    original = repository.crear_reserva_confirmada(
        inicio, 2, "Original", "600100020", "1", "810020"
    )
    bloqueante = repository.crear_reserva_confirmada(
        inicio + timedelta(hours=2), 2, "Bloqueante", "600100021", "1", "810021"
    )
    assert original["ok"] and bloqueante["ok"]

    before = repository.obtener_reserva_por_codigo("810020")
    resultado = repository.modificar_reserva_confirmada(
        original["reserva_id"], inicio + timedelta(hours=2), 2, "810022"
    )
    after = repository.obtener_reserva_por_codigo("810020")

    assert resultado == {"ok": False, "reason": "sin_disponibilidad"}
    assert after["id"] == before["id"]
    assert after["hora"] == before["hora"]
    assert repository.obtener_reserva_por_codigo("810022") is None


def test_modificacion_pierde_carrera_y_conserva_asignacion_previa(repository, db_session):
    dejar_una_mesa(db_session)
    inicio = futuro()
    original = repository.crear_reserva_confirmada(
        inicio, 2, "Original", "600100023", "1", "810023"
    )
    objetivo = inicio + timedelta(hours=1)
    bloqueo_listo = Event()
    permitir_commit = Event()
    errores = []

    def crear_bloqueante():
        try:
            with get_db_session() as session:
                mesa = session.execute(
                    select(Mesa).where(Mesa.ubicacion_id == "1").with_for_update()
                ).scalar_one()
                reserva = Reserva(
                    ubicacion_id="1", inicio=objetivo, fin=objetivo + timedelta(hours=1),
                    personas=2, nombre="Ganadora", telefono="600100024",
                    telefono_normalizado="600100024", estado="confirmada",
                    codigo_confirmacion="810024",
                )
                session.add(reserva)
                session.flush()
                session.add(
                    ReservaMesa(
                        reserva_id=reserva.id, mesa_pk=mesa.pk,
                        inicio=reserva.inicio, fin=reserva.fin,
                    )
                )
                session.flush()
                bloqueo_listo.set()
                assert permitir_commit.wait(timeout=5)
        except Exception as error:
            errores.append(error)
            bloqueo_listo.set()

    hilo = Thread(target=crear_bloqueante)
    hilo.start()
    assert bloqueo_listo.wait(timeout=5)
    assert not errores

    with ThreadPoolExecutor(max_workers=1) as pool:
        futura_modificacion = pool.submit(
            PostgresRepository().modificar_reserva_confirmada,
            original["reserva_id"], objetivo, 2, "810025",
        )
        permitir_commit.set()
        resultado = futura_modificacion.result(timeout=10)
    hilo.join(timeout=5)

    assert not hilo.is_alive()
    assert not errores
    assert resultado == {"ok": False, "reason": "sin_disponibilidad"}
    conservada = repository.obtener_reserva_por_codigo("810023")
    assert conservada is not None
    assert conservada["hora"] == inicio.strftime("%H:%M")
    assert repository.obtener_reserva_por_codigo("810025") is None


@pytest.mark.parametrize("round_no", range(3))
def test_concurrencia_10_conexiones_independientes_y_sin_huerfanas(
    repository, db_session, round_no
):
    dejar_una_mesa(db_session)
    inicio = futuro()

    def intentar(indice):
        codigo = f"82{round_no:02d}{indice:02d}"
        return PostgresRepository().crear_reserva_confirmada(
            inicio,
            2,
            f"Carrera {round_no}-{indice}",
            f"6001001{round_no}{indice:02d}",
            "1",
            codigo,
        )

    with ThreadPoolExecutor(max_workers=10) as pool:
        resultados = list(pool.map(intentar, range(10)))

    exitos = [resultado for resultado in resultados if resultado.get("ok")]
    assert len(exitos) == 1
    with get_db_session() as session:
        assert session.scalar(select(func.count()).select_from(Reserva)) == 1
        assert session.scalar(select(func.count()).select_from(ReservaMesa)) == 1
        assert session.execute(text("SELECT 1")).scalar_one() == 1


def test_zona_horaria_utc_cambio_de_dia_y_duracion_exacta(repository, db_session):
    inicio_utc = datetime(2026, 8, 20, 22, 30, tzinfo=timezone.utc)
    reserva = repository.crear_reserva_confirmada(
        inicio_utc, 2, "Cambio de día", "600100030", "1", "810030"
    )

    assert reserva["ok"] is True
    assert reserva["fecha"] == "2026-08-21"
    assert reserva["hora"] == "00:30"

    with get_db_session() as session:
        persistida = session.get(Reserva, reserva["reserva_id"])
        assert persistida.inicio.tzinfo is not None
        assert persistida.fin.tzinfo is not None
        assert persistida.fin - persistida.inicio == timedelta(hours=1)
        assert persistida.inicio.astimezone(MADRID).date().isoformat() == "2026-08-21"


def test_reservas_pasadas_se_excluyen_sin_datetimes_naive(repository, db_session):
    pasado = datetime.now(MADRID) - timedelta(days=5)
    reserva = repository.crear_reserva_confirmada(
        pasado, 2, "Pasada", "600100040", "1", "810040"
    )

    assert reserva["ok"] is True
    assert repository.obtener_reserva_por_codigo("810040") is None
    assert repository.obtener_reservas_por_nombre("Pasada") == []


def test_codigo_generado_tiene_seis_digitos_y_telefono_se_normaliza(repository, db_session):
    reserva = repository.crear_reserva_confirmada(
        futuro(), 2, "Teléfono Normalizado", "whatsapp:+34 600-100-060", "1"
    )

    assert reserva["ok"] is True
    assert re.fullmatch(r"\d{6}", reserva["codigo_confirmacion"])
    encontrada = repository.obtener_reserva_activa_por_telefono("600 100 060")
    assert encontrada is not None
    assert encontrada["id"] == reserva["reserva_id"]


def test_modificacion_exitosa_cancelacion_libera_mesa_y_doble_cancelacion_idempotente(
    repository, db_session
):
    dejar_una_mesa(db_session)
    inicio = futuro()
    original = repository.crear_reserva_confirmada(
        inicio, 2, "Ciclo", "600100050", "1", "810050"
    )
    modificada = repository.modificar_reserva_confirmada(
        original["reserva_id"], inicio + timedelta(hours=1), 2, "810051"
    )

    assert modificada["ok"] is True
    assert repository.obtener_reserva_por_codigo("810050") is None
    assert repository.obtener_reserva_por_codigo("810051")["hora"] == (
        inicio + timedelta(hours=1)
    ).strftime("%H:%M")

    assert repository.cancelar_reserva(original["reserva_id"]) == "cancelada"
    assert repository.cancelar_reserva(original["reserva_id"]) == "ya_cancelada"
    assert repository.obtener_reserva_por_codigo("810051") is None

    nueva = repository.crear_reserva_confirmada(
        inicio + timedelta(hours=1), 2, "Liberada", "600100051", "1", "810052"
    )
    assert nueva["ok"] is True
    with get_db_session() as session:
        assert session.scalar(
            select(func.count()).select_from(ReservaMesa).where(
                ReservaMesa.reserva_id == original["reserva_id"]
            )
        ) == 0


def test_carta_migracion_disponibilidad_instalacion_y_upgrade(fresh_installation):
    from pathlib import Path
    from alembic import command
    from alembic.config import Config as AlembicConfig
    from alchify.database.engine import engine
    cfg = AlembicConfig(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    with engine.begin() as connection:
        row = connection.execute(text("INSERT INTO productos_pedido (restaurant_id,nombre,precio_centimos) VALUES ('alchi-burger','Nuevo',100) RETURNING disponible_para_pedidos")).scalar_one()
        assert row is False
        connection.execute(text("DELETE FROM productos_pedido"))
    command.downgrade(cfg, 'a8c1d2e3f4b5')
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO productos_pedido (restaurant_id,nombre,precio_centimos,activo) VALUES ('alchi-burger','Anterior activo',100,true), ('alchi-burger','Anterior inactivo',200,false)"))
    finally:
        command.upgrade(cfg, 'head')
    with engine.begin() as connection:
        rows = connection.execute(text("SELECT activo,disponible_para_pedidos FROM productos_pedido ORDER BY id")).all()
        assert rows == [(True, True), (False, True)]
        assert connection.execute(text("INSERT INTO productos_pedido (restaurant_id,nombre,precio_centimos) VALUES ('alchi-burger','Posterior',100) RETURNING disponible_para_pedidos")).scalar_one() is False
        assert connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == Config.EXPECTED_SCHEMA_REVISION
