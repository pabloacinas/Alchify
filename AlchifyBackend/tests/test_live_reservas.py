import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch

from sqlalchemy import delete

from alchify.config import Config
from alchify.database.models import Mesa
from alchify.reservations import GestorReservas
from alchify.voice.live.orchestrator import LiveTurnOrchestrator


_DIAS_SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def dia_semana(fecha: str) -> str:
    return _DIAS_SEMANA[datetime.strptime(fecha, "%Y-%m-%d").weekday()]


def proximo_dia_abierto():
    for dias in range(1, 15):
        fecha = datetime.now() + timedelta(days=dias)
        if fecha.weekday() not in (0, 1):
            return fecha.strftime("%Y-%m-%d")
    raise RuntimeError("No se encontró un día abierto")


def _orchestrator(repository, db_session):
    db_session.execute(delete(Mesa))
    db_session.add_all(
        [
            Mesa(capacidad=2, ubicacion_id="1"),
            Mesa(capacidad=2, ubicacion_id="1"),
            Mesa(capacidad=4, ubicacion_id="1"),
            Mesa(capacidad=4, ubicacion_id="1"),
            Mesa(capacidad=6, ubicacion_id="1"),
        ]
    )
    db_session.commit()

    gestor = GestorReservas(llm_client=None)
    gestor.servicio.db = repository
    return LiveTurnOrchestrator(gestor=gestor, logger=lambda _message: None)


def test_flujo_reserva_live_tool_calling(repository, db_session, monkeypatch):
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "SMS")
    orchestrator = _orchestrator(repository, db_session)
    fecha = proximo_dia_abierto()
    orchestrator.registrar_turno_cliente(
        "Quiero una reserva en Comedor a las 14:00 para 2 personas."
    )

    with patch("alchify.messaging.service.enviar_comprobante_reserva_async") as envio:
        disponibilidad = asyncio.run(
            orchestrator.procesar(
                "call-1",
                "comprobar_disponibilidad",
                {
                    "fecha": fecha,
                    "dia_semana_indicado": dia_semana(fecha),
                    "hora": "14:00",
                    "personas": 2,
                    "ubicacion": "1",
                },
            )
        )
        assert disponibilidad.get("disponible") is True
        orchestrator.registrar_turno_cliente("Sí, correcto.")

        creada = asyncio.run(
            orchestrator.procesar(
                "call-2",
                "crear_reserva",
                {
                    "fecha": fecha,
                    "hora": "14:00",
                    "personas": 2,
                    "ubicacion": "1",
                    "nombre": "Pablo",
                    "telefono": "600123456",
                },
            )
        )

        assert creada.get("ok") or creada.get("exito")
        assert repository.obtener_reserva_activa_por_telefono("600123456")
        envio.assert_called_once()


def test_comprobar_disponibilidad_guardrail(repository, db_session):
    orchestrator = _orchestrator(repository, db_session)
    fecha = proximo_dia_abierto()

    resultado = asyncio.run(
        orchestrator.procesar(
            "call-g",
            "comprobar_disponibilidad",
            {
                "fecha": fecha,
                "dia_semana_indicado": dia_semana(fecha),
                "hora": None,
                "personas": None,
            },
        )
    )

    assert resultado.get("estado") == "datos_incompletos"
    assert "el número de comensales" in resultado.get("datos_faltantes", [])
    assert "la hora" in resultado["datos_faltantes"]


def test_comprobar_disponibilidad_rechaza_dia_y_fecha_contradictorios(repository, db_session):
    orchestrator = _orchestrator(repository, db_session)
    fecha = proximo_dia_abierto()
    dia_real = dia_semana(fecha)
    dia_incorrecto = next(dia for dia in _DIAS_SEMANA if dia != dia_real)
    orchestrator.registrar_turno_cliente(
        f"El {dia_incorrecto}, {fecha}, a las 14:00 para 2 personas en Comedor."
    )

    resultado = asyncio.run(
        orchestrator.procesar(
            "call-fecha-ambigua",
            "comprobar_disponibilidad",
            {
                "fecha": fecha,
                "dia_semana_indicado": dia_incorrecto,
                "hora": "14:00",
                "personas": 2,
                "ubicacion": "1",
            },
        )
    )

    assert resultado.get("estado") == "fecha_ambigua"
    assert resultado.get("dia_semana_calculado") == dia_real
