"""Política de antelación con reloj fijo, inventario y proveedores simulados."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest

from alchify import config as config_module
from alchify.config import Config
from alchify.reservations.providers import ProviderError
from alchify.reservations.providers.contract import ProviderCapabilities
from alchify.reservations.service import ServicioReservasReal
from alchify.voice.live.orchestrator import LiveTurnOrchestrator
from alchify.voice.live.response_policy import correction_after_tool_failure
from alchify.voice.live.tools import ejecutar_herramienta_live
from alchify.whatsapp_chatbot.service import WhatsAppChatbotService


DATE = "2030-10-06"  # Domingo abierto en el snapshot de pruebas.
ZONE = ZoneInfo("Europe/Madrid")


@pytest.fixture
def temporal_booking(booking, monkeypatch):
    monkeypatch.setattr("alchify.reservations.validators._ahora_restaurante", lambda ahora=None: booking.clock[0])
    return booking


@pytest.mark.parametrize("args,status", [
    ({"fecha": "2030-10-05"}, "fecha_invalida"),
    ({"fecha": "2030-10-07"}, "fecha_invalida"),
    ({"fecha": DATE, "dia_semana_indicado": "lunes"}, "fecha_ambigua"),
    ({"fecha": DATE, "hora": "12:00"}, "hora_invalida"),
    ({"fecha": DATE, "hora": "13:00"}, "hora_invalida"),
    ({"fecha": DATE, "hora": "14:30"}, "antelacion_insuficiente"),
    ({"fecha": DATE, "hora": "15:00"}, "fecha_hora_admisible"),
    ({"fecha": DATE}, "fecha_admisible"),
])
def test_early_validation_without_people_or_location(temporal_booking, args, status):
    result = ejecutar_herramienta_live("validar_fecha_hora_reserva", args, temporal_booking.service)
    assert result["estado"] == status
    assert result["consulta_realizada"] is False
    assert not result.get("alternativas")
    assert temporal_booking.repo.mock_calls == []


@pytest.mark.parametrize("manual,minutes", [(True, 60), (False, 0)])
def test_early_notice_preserves_manual_and_disabled_policy(temporal_booking, monkeypatch, manual, minutes):
    monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", manual)
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", minutes)
    result = ejecutar_herramienta_live("validar_fecha_hora_reserva", {"fecha": DATE, "hora": "14:30"}, temporal_booking.service)
    assert result["estado"] == "fecha_hora_admisible"
    assert temporal_booking.repo.mock_calls == []


def test_early_validation_observes_exceptional_closure(temporal_booking):
    from dataclasses import replace
    from datetime import date
    from alchify.restaurant.runtime import ScheduleException, configure_restaurant, get_restaurant_config
    config = get_restaurant_config()
    configure_restaurant(replace(config, schedule_exceptions=(ScheduleException(date(2030, 10, 6), "kitchen", True, None, None),)))
    result = ejecutar_herramienta_live("validar_fecha_hora_reserva", {"fecha": DATE}, temporal_booking.service)
    assert result["estado"] == "fecha_invalida"
    assert temporal_booking.repo.mock_calls == []


def test_early_validation_does_not_apply_to_integrated_provider(temporal_booking, monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    result = ejecutar_herramienta_live("validar_fecha_hora_reserva", {"fecha": "2030-10-07"}, temporal_booking.service)
    assert result["estado"] == "validacion_no_aplicable"
    assert temporal_booking.repo.mock_calls == []


def test_early_validation_cannot_block_active_modification(temporal_booking, monkeypatch):
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=temporal_booking.service), logger=lambda *_: None)
    monkeypatch.setattr(orchestrator, "_obtener_modificacion_activa", lambda: {"codigo": "ABC123"})
    result = asyncio.run(orchestrator.procesar("early-modification", "validar_fecha_hora_reserva", {"fecha": DATE, "hora": "14:30"}))
    assert result["estado"] == "validacion_no_aplicable"
    assert temporal_booking.repo.mock_calls == []


def test_early_validation_cannot_block_active_cancellation(temporal_booking):
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=temporal_booking.service), logger=lambda *_: None)
    orchestrator._crear_propuesta("cancelacion", {"fecha": DATE, "hora": "14:30"})
    result = asyncio.run(orchestrator.procesar("early-cancellation", "validar_fecha_hora_reserva", {"fecha": DATE, "hora": "14:30"}))
    assert result["estado"] == "validacion_no_aplicable"
    assert temporal_booking.repo.mock_calls == []


def test_early_validation_invalidates_previous_new_booking_proposal(temporal_booking):
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=temporal_booking.service), logger=lambda *_: None)
    proposal = orchestrator._crear_propuesta("reserva", {"fecha": DATE, "hora": "15:00", "personas": 2, "ubicacion": "Comedor", "nombre": "Ana"})
    result = asyncio.run(orchestrator.procesar("early-correction", "validar_fecha_hora_reserva", {"fecha": DATE, "hora": "14:30"}))
    assert result["estado"] == "antelacion_insuficiente"
    assert orchestrator._obtener_propuesta_pendiente() is None
    assert temporal_booking.repo.mock_calls == []


@pytest.fixture
def booking(monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "complete")
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 60)
    monkeypatch.setattr(Config, "MESSAGE_CHANNEL", "none")
    monkeypatch.setattr(Config, "TRANSFER_ENABLED", True)
    clock = [datetime(2030, 10, 6, 14, 0, tzinfo=ZONE)]
    reservation = {
        "id": 7, "fecha": DATE, "hora": "14:30", "personas": 2,
        "ubicacion_id": "1", "nombre": "Ana", "telefono": "600111222",
        "codigo_confirmacion": "ABC123", "actualizado_en": "2030-10-01T10:00:00+00:00",
    }
    repo = Mock(spec=[
        "encontrar_combinacion_mesas_disponibles", "buscar_huecos_alternativos",
        "finalizar_reservas_vencidas", "crear_reserva_confirmada", "crear_solicitud_pendiente",
        "modificar_reserva_confirmada", "obtener_reserva_por_id", "obtener_reserva_por_codigo",
        "obtener_reservas_activas_por_telefono",
    ])
    repo.encontrar_combinacion_mesas_disponibles.return_value = [{"id": 1, "capacidad": 4}]
    repo.buscar_huecos_alternativos.return_value = []
    repo.obtener_reserva_por_id.return_value = reservation
    repo.obtener_reserva_por_codigo.return_value = reservation
    repo.obtener_reservas_activas_por_telefono.return_value = [reservation]
    repo.crear_reserva_confirmada.return_value = {"ok": True, "codigo_confirmacion": "NEW123", "reserva_id": 8}
    repo.modificar_reserva_confirmada.return_value = {"ok": True, "codigo_confirmacion": "NEW456"}
    repo.crear_solicitud_pendiente.return_value = {"ok": True, "pendiente": True, "reserva_id": 8}
    provider = SimpleNamespace(name="alchify", capabilities=lambda: ProviderCapabilities())
    service = ServicioReservasReal(repo, provider, clock=lambda: clock[0])
    service._despachar_notificaciones = Mock()
    return SimpleNamespace(service=service, repo=repo, clock=clock, reservation=reservation)


@pytest.mark.parametrize("value, expected", [(None, 0), ("", 0), ("  ", 0), ("0", 0), ("60", 60)])
def test_notice_environment_defaults_and_values(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("MIN_BOOKING_NOTICE_MINUTES", raising=False)
    else:
        monkeypatch.setenv("MIN_BOOKING_NOTICE_MINUTES", value)
    assert config_module._min_booking_notice_minutes() == expected


@pytest.mark.parametrize("value", ["-1", "1.5", "una hora", "+60", "60.0", "1e2", "NaN", "Infinity", "60,0", "６０"])
def test_notice_environment_rejects_invalid_values(monkeypatch, value):
    monkeypatch.setenv("MIN_BOOKING_NOTICE_MINUTES", value)
    with pytest.raises(ValueError, match="MIN_BOOKING_NOTICE_MINUTES"):
        config_module._min_booking_notice_minutes()


def test_block_checks_only_allowed_slots_with_real_schedule(booking):
    result = booking.service.consultar_disponibilidad_reservas(DATE, "14:30", 2, ubicacion_id="1")
    assert result["reason"] == "antelacion_insuficiente"
    # La regla existente admite el extremo 15:30; no ofrecer horas posteriores.
    assert result["alternatives"] == ["15:00", "15:30"]
    calls = booking.repo.encontrar_combinacion_mesas_disponibles.call_args_list
    assert [call.args[1] for call in calls] == ["15:00", "15:30"]
    assert all(call.kwargs["ubicacion_id"] == "1" for call in calls)
    booking.repo.finalizar_reservas_vencidas.assert_not_called()


@pytest.mark.parametrize("hour", ["15:00", "15:30"])
def test_boundary_and_later_use_existing_availability(booking, hour):
    assert booking.service.consultar_disponibilidad_reservas(DATE, hour, 2)["available"]
    booking.repo.encontrar_combinacion_mesas_disponibles.assert_called_once()
    booking.repo.buscar_huecos_alternativos.assert_not_called()


@pytest.mark.parametrize("channel", ["voz", "whatsapp", "asistente_textual"])
def test_block_prevents_write_and_notifications_even_after_insistence(booking, channel):
    for _ in range(2):
        result = booking.service.crear_reserva_confirmada(
            DATE, "14:30", 2, "Ana", "600111222", ubicacion_id="1", origen=channel,
        )
        assert result["reason"] == "antelacion_insuficiente"
    booking.repo.crear_reserva_confirmada.assert_not_called()
    booking.service._despachar_notificaciones.assert_not_called()


@pytest.mark.parametrize("disabled", ["zero", "staff", "manual_confirmation"])
def test_disabled_staff_and_manual_confirmation_preserve_creation(booking, monkeypatch, disabled):
    origin = "voz"
    if disabled == "zero":
        monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 0)
    elif disabled == "staff":
        origin = "aplicacion"
    else:
        monkeypatch.setattr(Config, "RESERVATIONS_REQUIRE_CONFIRMATION", True)
    assert booking.service.crear_reserva_confirmada(DATE, "14:30", 2, "Ana", "600111222", origen=origin)["ok"]
    method = booking.repo.crear_solicitud_pendiente if disabled == "manual_confirmation" else booking.repo.crear_reserva_confirmada
    method.assert_called_once()
    booking.repo.encontrar_combinacion_mesas_disponibles.assert_not_called()


def test_notice_rounds_up_and_checks_bounded_alternatives(booking, monkeypatch):
    monkeypatch.setattr("alchify.reservations.service.is_service_open", lambda *_: True)
    booking.clock[0] += timedelta(seconds=1)
    booking.repo.encontrar_combinacion_mesas_disponibles.side_effect = lambda date, hour, *a, **kw: [] if hour == "15:30" else [{"id": 1}]
    result = booking.service.consultar_disponibilidad_reservas(DATE, "14:30", 2)
    assert result["alternatives"] == ["16:00", "16:30", "17:00"]
    booking.repo.encontrar_combinacion_mesas_disponibles.reset_mock(side_effect=True)
    booking.repo.encontrar_combinacion_mesas_disponibles.return_value = []
    result = booking.service.consultar_disponibilidad_reservas(DATE, "14:30", 2)
    assert result["alternatives"] == []
    assert booking.repo.encontrar_combinacion_mesas_disponibles.call_count == 7
    assert booking.repo.encontrar_combinacion_mesas_disponibles.call_args.args[1] == "18:30"


def test_no_alternative_is_offered_for_another_day(booking):
    booking.clock[0] = datetime(2030, 10, 6, 23, 20, tzinfo=ZONE)
    result = booking.service.consultar_disponibilidad_reservas(DATE, "23:30", 2)
    assert result["alternatives"] == []
    booking.repo.encontrar_combinacion_mesas_disponibles.assert_not_called()


@pytest.mark.parametrize("now, date, requested, expected", [
    (datetime(2030, 10, 6, 12, 0, tzinfo=timezone.utc), DATE, "14:30", "15:00"),
    (datetime(2030, 3, 31, 0, 20, tzinfo=timezone.utc), "2030-03-31", "01:30", "03:30"),
    (datetime(2030, 10, 27, 0, 45, tzinfo=timezone.utc), "2030-10-27", "02:30", "03:00"),
])
def test_uses_elapsed_time_across_timezone_and_dst(booking, monkeypatch, now, date, requested, expected):
    monkeypatch.setattr("alchify.reservations.service.is_service_open", lambda *_: True)
    booking.clock[0] = now
    result = booking.service.consultar_disponibilidad_reservas(date, requested, 2)
    assert result["alternatives"][0] == expected


def test_modification_blocks_only_changes_of_arrival(booking):
    same = booking.service.consultar_disponibilidad_reservas(DATE, "14:30", 4, exclude_reserva_id=7, ubicacion_id="1")
    assert same["available"]
    assert booking.service.modificar_reserva_confirmada(7, DATE, "14:30", 4, origen="whatsapp")["ok"]
    booking.repo.modificar_reserva_confirmada.reset_mock()
    blocked = booking.service.modificar_reserva_confirmada(7, DATE, "14:45", 4, origen="whatsapp")
    assert blocked["reason"] == "antelacion_insuficiente"
    booking.repo.modificar_reserva_confirmada.assert_not_called()
    assert booking.repo.encontrar_combinacion_mesas_disponibles.call_args.kwargs["exclude_reserva_id"] == 7


def test_staff_modification_is_exempt(booking):
    assert booking.service.modificar_reserva_confirmada(7, DATE, "14:45", 4, origen="aplicacion")["ok"]
    booking.repo.obtener_reserva_por_id.assert_not_called()


def test_integrated_provider_checks_candidates_without_local_inventory(booking, monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    provider = Mock()
    provider.name = "covermanager"
    provider.check_availability.side_effect = [
        ProviderError("timeout", "No disponible"),
        {"available": True, "requires_action": True},
        {"available": True}, {"available": True}, {"available": True},
    ]
    booking.service.provider = provider
    result = booking.service.crear_reserva_confirmada(DATE, "14:30", 2, "Ana", "600111222", origen="voz")
    assert result["alternatives"] == ["16:00", "16:30", "17:00"]
    assert [call.args[0].time for call in provider.check_availability.call_args_list] == ["15:00", "15:30", "16:00", "16:30", "17:00"]
    booking.repo.encontrar_combinacion_mesas_disponibles.assert_not_called()
    provider.create_reservation.assert_not_called()
    booking.service._despachar_notificaciones.assert_not_called()


@pytest.mark.parametrize("minutes", [30, 60])
@pytest.mark.parametrize("has_alternatives", [False, True])
def test_voice_keeps_distinct_status_and_transfer_policy(booking, monkeypatch, minutes, has_alternatives):
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", minutes)
    booking.repo.encontrar_combinacion_mesas_disponibles.return_value = [{"id": 1}] if has_alternatives else []
    for enabled in (True, False):
        monkeypatch.setattr(Config, "TRANSFER_ENABLED", enabled)
        result = ejecutar_herramienta_live("comprobar_disponibilidad", {
            "fecha": DATE, "hora": "14:15", "personas": 2, "ubicacion": "1",
        }, booking.service)
        assert result["estado"] == "antelacion_insuficiente"
        assert result["transferencia_disponible"] is enabled
        result["hora_para_voz"] = "las dos y cuarto de la tarde"
        result["alternativas_para_voz"] = ["las tres de la tarde"] if has_alternatives else []
        instruction = correction_after_tool_failure("preparar_reserva", result)
        assert f"Por teléfono no puedo reservar con menos de {minutes} minutos de antelación" in instruction
        assert "las dos y cuarto de la tarde" in instruction
        assert ("las tres de la tarde" in instruction) is has_alternatives
        assert ("solicitar_confirmacion_transferencia" in instruction) is enabled
        if enabled:
            assert "En esa misma respuesta, incluso si hay alternativas" in instruction
            assert "Espera su aceptación en el turno siguiente" in instruction
        else:
            assert "contacte directamente con el restaurante; no ofrezcas transferir" in instruction
    booking.repo.crear_reserva_confirmada.assert_not_called()


def test_voice_late_confirmation_invalidates_proposal_and_preserves_reason(booking, monkeypatch):
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 30)
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=booking.service), logger=lambda *_: None)
    orchestrator.registrar_turno_cliente("Reserva el domingo a las 14:30 para dos en Comedor a nombre de Ana, teléfono 600111222")
    proposal = orchestrator._crear_propuesta("reserva", {
        "fecha": DATE, "hora": "14:30", "personas": 2, "ubicacion_id": "1",
        "nombre": "Ana", "telefono": "600111222",
    })
    orchestrator.registrar_turno_asistente("El domingo a las dos y media para dos en Comedor, Ana, teléfono 600111222. ¿Confirmas?")
    orchestrator.registrar_turno_cliente("Sí")
    booking.clock[0] += timedelta(minutes=5)
    result = asyncio.run(orchestrator.procesar("late", "confirmar_reserva", {}))
    assert result["estado"] == "antelacion_insuficiente"
    assert result["hora_para_voz"]
    assert orchestrator._propuestas[proposal["proposal_id"]]["estado"] == "invalidada"
    booking.repo.crear_reserva_confirmada.assert_not_called()


def test_voice_transfer_requires_next_turn_acceptance(booking):
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=booking.service), logger=lambda *_: None)
    orchestrator.registrar_turno_cliente("No, tiene que ser a las dos y media")
    assert not asyncio.run(orchestrator.procesar("early", "transferir_a_camarero", {"confirmado_por_cliente": True}))["exito"]
    asyncio.run(orchestrator.procesar("ask", "solicitar_confirmacion_transferencia", {}))
    assert not asyncio.run(orchestrator.procesar("same-turn", "transferir_a_camarero", {"confirmado_por_cliente": True}))["exito"]
    orchestrator.registrar_turno_asistente("¿Quieres que te pase con el restaurante?")
    orchestrator.registrar_turno_cliente("Sí, pásame")
    assert asyncio.run(orchestrator.procesar("accepted", "transferir_a_camarero", {"confirmado_por_cliente": True}))["exito"]


def test_voice_prepare_block_then_accept_available_time(booking):
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=booking.service), logger=lambda *_: None)
    orchestrator.registrar_turno_cliente("Reserva el domingo a las 14:30 para dos personas en Comedor, Ana, teléfono 600111222")
    data = {"fecha": DATE, "hora": "14:30", "personas": 2, "ubicacion": "Comedor", "nombre": "Ana", "telefono": "600111222"}
    blocked = asyncio.run(orchestrator.procesar("blocked-prepare", "preparar_reserva", data))
    assert blocked["estado"] == "antelacion_insuficiente"
    assert not orchestrator._propuesta_pendiente_id
    orchestrator.registrar_turno_asistente("No puedo confirmarla a las dos y media; tenemos sitio a las tres. ¿Te encaja?")
    orchestrator.registrar_turno_cliente("Sí, a las 15:00")
    proposal = asyncio.run(orchestrator.procesar("alternative-prepare", "preparar_reserva", {**data, "hora": "15:00"}))
    assert proposal["estado"] == "propuesta_preparada"
    orchestrator.registrar_turno_asistente("Ana, domingo a las tres, dos personas en Comedor, teléfono 600111222. ¿Confirmas?")
    orchestrator.registrar_turno_cliente("Sí")
    confirmed = asyncio.run(orchestrator.procesar("alternative-confirm", "confirmar_reserva", {}))
    assert confirmed["exito"]
    booking.repo.crear_reserva_confirmada.assert_called_once()
    assert booking.repo.crear_reserva_confirmada.call_args.args[1] == "15:00"


def test_voice_blocked_modification_recovers_without_creating_another_reservation(booking):
    booking.reservation["hora"] = "15:00"
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=booking.service), logger=lambda *_: None)
    orchestrator.registrar_turno_cliente("Cambia mi reserva ABC123 a las 14:30 para cuatro personas")
    blocked = asyncio.run(orchestrator.procesar("blocked-change", "preparar_modificacion", {"codigo": "ABC123", "hora": "14:30", "personas": 4}))
    assert blocked["estado"] == "antelacion_insuficiente"
    assert not orchestrator._propuesta_pendiente_id
    orchestrator.registrar_turno_asistente("No puedo confirmar el cambio a las dos y media; tenemos sitio a las tres. ¿Te encaja?")
    orchestrator.registrar_turno_cliente("Sí, a las 15:00")
    # Gemini puede usar preparar_reserva después de elegir la alternativa.
    proposal = asyncio.run(orchestrator.procesar("recover-change", "preparar_reserva", {"hora": "15:00"}))
    assert proposal["operacion"] == "modificacion"
    assert proposal["datos"]["personas"] == 4
    orchestrator.registrar_turno_asistente("Cambio al domingo a las tres para cuatro en Comedor. ¿Confirmas?")
    orchestrator.registrar_turno_cliente("Sí")
    confirmed = asyncio.run(orchestrator.procesar("confirm-change", "confirmar_modificacion", {}))
    assert confirmed["exito"]
    booking.repo.modificar_reserva_confirmada.assert_called_once()
    booking.repo.crear_reserva_confirmada.assert_not_called()


def test_whatsapp_block_and_accept_alternative(booking):
    chatbot = WhatsAppChatbotService(booking.service)
    state = {"_turn_index": 1}
    args = {"fecha": DATE, "hora": "14:30", "personas": 2, "ubicacion": "1", "nombre": "Ana"}
    response = chatbot._tool_prepare_create(state, args, "Reserva para dos en Comedor a las 14:30, Ana")
    assert "No puedo confirmarte automáticamente" in response["respuesta"]
    assert "15:00" in response["respuesta"]
    assert not state.get("proposal")
    state["_turn_index"] = 2
    accepted = chatbot._tool_prepare_create(state, {"hora": "15:00"}, "A las 15:00")
    assert accepted["propuesta"]
    state["_turn_index"] = 3
    final = chatbot._tool_confirm("600111222", state)
    assert "Tu reserva está confirmada" in final["respuesta"]
    booking.repo.crear_reserva_confirmada.assert_called_once()
    assert booking.repo.crear_reserva_confirmada.call_args.args[1] == "15:00"


def test_whatsapp_availability_block_has_contact_without_transfer(booking):
    chatbot = WhatsAppChatbotService(booking.service)
    response = chatbot._tool_check_availability({"fecha": DATE, "hora": "14:30", "personas": 2, "ubicacion": "1"}, {})
    assert response["estado"] == "antelacion_insuficiente"
    assert response["transferencia_disponible"] is False
    assert "contacta directamente" in response["respuesta"]


def test_whatsapp_confirmation_expired_notice_preserves_draft(booking, monkeypatch):
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 30)
    chatbot = WhatsAppChatbotService(booking.service)
    state = {"_turn_index": 1}
    chatbot._tool_prepare_create(state, {"fecha": DATE, "hora": "14:30", "personas": 2, "ubicacion": "1", "nombre": "Ana"}, "A las 14:30")
    assert state.get("proposal")
    state["_turn_index"] = 2
    booking.clock[0] += timedelta(minutes=1)
    result = chatbot._tool_confirm("600111222", state)
    assert "No puedo confirmarte automáticamente" in result["respuesta"]
    assert state["data"]["nombre"] == "Ana"
    assert not state.get("proposal")
    booking.repo.crear_reserva_confirmada.assert_not_called()
    booking.service._despachar_notificaciones.assert_not_called()


def test_whatsapp_insistence_and_no_alternatives_never_prepare_a_proposal(booking):
    booking.repo.encontrar_combinacion_mesas_disponibles.return_value = []
    chatbot = WhatsAppChatbotService(booking.service)
    state = {"_turn_index": 1}
    args = {"fecha": DATE, "hora": "14:30", "personas": 2, "ubicacion": "1", "nombre": "Ana"}
    for body in ("A las 14:30", "No, solo puedo a las 14:30"):
        result = chatbot._tool_prepare_create(state, args, body)
        assert "contacta directamente" in result["respuesta"]
        assert "Tenemos sitio" not in result["respuesta"]
        assert not state.get("proposal")
        state["_turn_index"] += 1
    assert chatbot._tool_confirm("600111222", state)["estado"] == "propuesta_no_encontrada"
    booking.repo.crear_reserva_confirmada.assert_not_called()


def test_whatsapp_modification_can_keep_arrival_or_recover_after_block(booking):
    chatbot = WhatsAppChatbotService(booking.service)
    state = {"_turn_index": 1}
    chatbot._remember_selected(state, booking.reservation, source="tool_list")
    same = chatbot._tool_prepare_modify("600111222", state, {"personas": 4}, "Para cuatro personas")
    assert same["propuesta"]
    blocked = chatbot._tool_prepare_modify("600111222", state, {"hora": "14:45"}, "A las 14:45")
    assert "No puedo confirmarte automáticamente" in blocked["respuesta"]
    assert not state.get("proposal")
    alternative = chatbot._tool_prepare_modify("600111222", state, {"hora": "15:00"}, "A las 15:00")
    assert alternative["propuesta"]["personas"] == 4
    state["_turn_index"] = 2
    assert "se ha modificado correctamente" in chatbot._tool_confirm("600111222", state)["respuesta"]
    assert booking.repo.modificar_reserva_confirmada.call_args.args[2] == "15:00"


def test_whatsapp_late_modification_keeps_reservation_and_changes(booking, monkeypatch):
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 30)
    booking.reservation["hora"] = "15:00"
    chatbot = WhatsAppChatbotService(booking.service)
    state = {"_turn_index": 1}
    chatbot._remember_selected(state, booking.reservation, source="tool_list")
    chatbot._tool_prepare_modify("600111222", state, {"hora": "14:30", "personas": 4}, "A las 14:30 para cuatro personas")
    assert state.get("proposal")
    state["_turn_index"] = 2
    booking.clock[0] += timedelta(minutes=1)
    result = chatbot._tool_confirm("600111222", state)
    assert "No puedo confirmarte automáticamente" in result["respuesta"]
    assert state["reservation_id"] == 7
    assert state["changes"]["personas"] == 4
    assert not state.get("proposal")
    booking.repo.modificar_reserva_confirmada.assert_not_called()


def test_integrated_modification_keeps_original_hour_exempt(booking, monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    provider = Mock()
    provider.name = "covermanager"
    provider.get_reservation.return_value = {**booking.reservation, "id": "external-id"}
    provider.update_reservation.return_value = {"ok": True}
    provider.capabilities.return_value = ProviderCapabilities(provider_sends_receipts=True)
    booking.service.provider = provider
    booking.service._external_write = lambda operation, key, command, callback: callback()
    assert booking.service.modificar_reserva_confirmada("external-id", DATE, "14:30", 4, origen="whatsapp")["ok"]
    provider.update_reservation.assert_called_once()
    provider.check_availability.assert_not_called()
    provider.update_reservation.reset_mock()
    provider.check_availability.return_value = {"available": False}
    assert booking.service.modificar_reserva_confirmada("external-id", DATE, "14:45", 4, origen="whatsapp")["reason"] == "antelacion_insuficiente"
    provider.update_reservation.assert_not_called()


def test_voice_correction_to_blocked_hour_cannot_confirm_previous_proposal(booking):
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=booking.service), logger=lambda *_: None)
    data = {"fecha": DATE, "hora": "15:30", "personas": 2, "ubicacion": "Comedor", "nombre": "Ana", "telefono": "600111222"}
    orchestrator.registrar_turno_cliente("Reserva el domingo a las 15:30 para dos personas en Comedor, Ana, teléfono 600111222")
    first = asyncio.run(orchestrator.procesar("first-proposal", "preparar_reserva", data))
    assert first["estado"] == "propuesta_preparada"
    orchestrator.registrar_turno_asistente("Domingo a las tres y media para dos en Comedor, Ana. ¿Confirmas?")
    orchestrator.registrar_turno_cliente("No, a las 14:30")
    blocked = asyncio.run(orchestrator.procesar("blocked-correction", "preparar_reserva", {**data, "hora": "14:30"}))
    assert blocked["estado"] == "antelacion_insuficiente"
    orchestrator.registrar_turno_asistente("No puedo confirmarla a las dos y media. ¿Quieres otra hora?")
    orchestrator.registrar_turno_cliente("Sí, pero a las dos y media")
    result = asyncio.run(orchestrator.procesar("wrong-confirm", "confirmar_reserva", {"proposal_id": first["proposal_id"]}))
    assert not result.get("exito")
    booking.repo.crear_reserva_confirmada.assert_not_called()


def test_voice_blocked_modification_invalidates_older_pending_change(booking):
    booking.reservation["hora"] = "15:00"
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=booking.service), logger=lambda *_: None)
    orchestrator.registrar_turno_cliente("Cambia mi reserva ABC123 a las 15:30 para cuatro personas")
    first = asyncio.run(orchestrator.procesar("first-modify", "preparar_modificacion", {"codigo": "ABC123", "hora": "15:30", "personas": 4}))
    assert first["estado"] == "propuesta_preparada"
    orchestrator.registrar_turno_asistente("Cambio a las tres y media para cuatro. ¿Confirmas?")
    orchestrator.registrar_turno_cliente("No, a las 14:30")
    blocked = asyncio.run(orchestrator.procesar("blocked-modify", "preparar_modificacion", {"hora": "14:30"}))
    assert blocked["estado"] == "antelacion_insuficiente"
    orchestrator.registrar_turno_asistente("No puedo confirmar a las dos y media. ¿Quieres otra hora?")
    orchestrator.registrar_turno_cliente("Sí, pero a las dos y media")
    result = asyncio.run(orchestrator.procesar("wrong-modify-confirm", "confirmar_modificacion", {}))
    assert not result.get("exito")
    booking.repo.modificar_reserva_confirmada.assert_not_called()


@pytest.mark.parametrize("operation", ["create", "modify"])
def test_backend_delay_cannot_cross_notice_boundary_before_write(booking, operation):
    def delay():
        booking.clock[0] += timedelta(seconds=2)
    booking.repo.finalizar_reservas_vencidas.side_effect = delay
    if operation == "create":
        result = booking.service.crear_reserva_confirmada(DATE, "15:00", 2, "Ana", "600111222", origen="voz")
        method = booking.repo.crear_reserva_confirmada
    else:
        result = booking.service.modificar_reserva_confirmada(7, DATE, "15:00", 2, origen="voz")
        method = booking.repo.modificar_reserva_confirmada
    assert result.get("reason") == "antelacion_insuficiente"
    method.assert_not_called()


def test_changing_date_cannot_use_unchanged_hour_exemption(booking):
    booking.reservation["fecha"] = "2030-10-05"
    result = booking.service.modificar_reserva_confirmada(7, DATE, "14:30", 2, origen="whatsapp")
    assert result["reason"] == "antelacion_insuficiente"
    booking.repo.modificar_reserva_confirmada.assert_not_called()


def test_later_day_is_allowed_even_if_clock_time_is_earlier(booking):
    assert booking.service.crear_reserva_confirmada("2030-10-09", "13:00", 2, "Ana", "600111222", origen="voz")["ok"]


def test_closed_weekday_never_yields_verified_alternatives(booking):
    booking.clock[0] = datetime(2030, 10, 7, 14, tzinfo=ZONE)  # Lunes cerrado.
    result = booking.service.consultar_disponibilidad_reservas("2030-10-07", "14:30", 2)
    assert result["reason"] == "antelacion_insuficiente"
    assert result["alternatives"] == []
    booking.repo.encontrar_combinacion_mesas_disponibles.assert_not_called()


def test_naive_clock_fails_without_writing_reservation(booking):
    booking.clock[0] = booking.clock[0].replace(tzinfo=None)
    with pytest.raises(ValueError, match="zona horaria"):
        booking.service.crear_reserva_confirmada(DATE, "15:00", 2, "Ana", "600111222", origen="voz")
    booking.repo.crear_reserva_confirmada.assert_not_called()


def test_repeated_dst_hour_does_not_offer_a_time_that_would_be_blocked_again(booking, monkeypatch):
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", 30)
    monkeypatch.setattr("alchify.reservations.service.is_service_open", lambda *_: True)
    booking.clock[0] = datetime(2030, 10, 27, 0, 40, tzinfo=timezone.utc)
    result = booking.service.consultar_disponibilidad_reservas("2030-10-27", "02:00", 2)
    assert result["alternatives"][0] == "03:00"
    for hour in result["alternatives"]:
        check = booking.service.consultar_disponibilidad_reservas("2030-10-27", hour, 2)
        assert check.get("reason") != "antelacion_insuficiente"


def test_datetime_modification_signature_still_blocks_without_losing_party_size(booking):
    booking.reservation["hora"] = "15:30"
    result = booking.service.modificar_reserva_confirmada(
        7, datetime(2030, 10, 6, 14, 30, tzinfo=ZONE), 4, "810005", origen="asistente_textual",
    )
    assert result["reason"] == "antelacion_insuficiente"
    assert booking.repo.encontrar_combinacion_mesas_disponibles.call_args.args[2] == 4
    booking.repo.modificar_reserva_confirmada.assert_not_called()


@pytest.mark.parametrize("integrated", [False, True])
def test_availability_query_delay_refreshes_notice_before_preparing_proposal(booking, monkeypatch, integrated):
    if integrated:
        monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
        provider = Mock()
        provider.name = "covermanager"
        def delayed_availability(*_):
            booking.clock[0] += timedelta(seconds=2)
            return {"available": True}
        provider.check_availability.side_effect = delayed_availability
        booking.service.provider = provider
    else:
        def delayed_availability(*_, **kwargs):
            booking.clock[0] += timedelta(seconds=2)
            return [{"id": 1}]
        booking.repo.encontrar_combinacion_mesas_disponibles.side_effect = delayed_availability
    result = booking.service.consultar_disponibilidad_reservas(DATE, "15:00", 2)
    assert result.get("reason") == "antelacion_insuficiente"
    assert "15:00" not in result["alternatives"]


def test_slow_alternative_query_does_not_offer_newly_expired_candidate(booking):
    def delayed_first(date, hour, *_args, **_kwargs):
        if hour == "15:00":
            booking.clock[0] += timedelta(minutes=1)
        return [{"id": 1}]
    booking.repo.encontrar_combinacion_mesas_disponibles.side_effect = delayed_first
    result = booking.service.consultar_disponibilidad_reservas(DATE, "14:30", 2)
    assert result["alternatives"] == ["15:30"]


def test_whatsapp_zone_change_survives_blocked_correction(booking):
    booking.reservation["hora"] = "15:00"
    chatbot = WhatsAppChatbotService(booking.service)
    state = {"_turn_index": 1}
    chatbot._remember_selected(state, booking.reservation, source="tool_list")
    first = chatbot._tool_prepare_modify("600111222", state, {"hora": "15:30", "ubicacion": "2"}, "A las 15:30 en Terraza")
    assert first["propuesta"]["ubicacion"] == "Terraza"
    blocked = chatbot._tool_prepare_modify("600111222", state, {"hora": "14:30"}, "Mejor a las 14:30")
    assert "No puedo confirmarte automáticamente" in blocked["respuesta"]
    assert booking.repo.encontrar_combinacion_mesas_disponibles.call_args.kwargs["ubicacion_id"] == "2"
    recovered = chatbot._tool_prepare_modify("600111222", state, {"hora": "15:30"}, "Vale, a las 15:30")
    assert recovered["propuesta"]["ubicacion"] == "Terraza"


def test_notice_does_not_make_an_invisible_walk_in_visible(booking):
    # La sala podría estar llena sin que exista ninguna fila de reservas.
    # El inventario conocido tiene exactamente la misma apariencia en ambos casos.
    blocked = booking.service.crear_reserva_confirmada(DATE, "14:30", 2, "Ana", "600111222", origen="voz")
    assert blocked["reason"] == "antelacion_insuficiente"
    allowed = booking.service.crear_reserva_confirmada(DATE, "15:30", 2, "Ana", "600111222", origen="voz")
    assert allowed["ok"]
    # Documenta el límite: fuera de la ventana vuelve a decidir la agenda conocida.


@pytest.mark.parametrize("minutes", [0, 1, 30, 60, 90, 180])
@pytest.mark.parametrize("offset", [-60, -0.000001, 0, 0.000001, 1, 30, 1800])
@pytest.mark.parametrize("zone", ["Europe/Madrid", "America/New_York", "Pacific/Kiritimati", "UTC"])
def test_notice_boundary_matrix(booking, monkeypatch, minutes, offset, zone):
    from dataclasses import replace
    from alchify.restaurant.runtime import configure_restaurant, get_restaurant_config
    configure_restaurant(replace(get_restaurant_config(), timezone=zone))
    monkeypatch.setattr(Config, "MIN_BOOKING_NOTICE_MINUTES", minutes)
    monkeypatch.setattr("alchify.reservations.service.is_service_open", lambda *_: True)
    booking.clock[0] = datetime(2030, 10, 6, 14, tzinfo=ZoneInfo(zone))
    start = booking.clock[0].astimezone(timezone.utc) + timedelta(minutes=minutes, seconds=offset)
    result = booking.service._booking_notice_block(start, None, 2, ubicacion_id="1")
    assert bool(result) is (minutes > 0 and offset < 0)
    if result:
        assert 1 <= len(result["alternatives"]) <= 3
        for hour in result["alternatives"]:
            candidate = booking.service._booking_start(result["fecha"], hour)
            assert candidate.astimezone(timezone.utc) >= booking.clock[0].astimezone(timezone.utc) + timedelta(minutes=minutes)
            assert candidate.minute in (0, 30)


@pytest.mark.parametrize("enabled, accepted", [(False, True), (True, False)])
def test_voice_transfer_disabled_or_refused_never_authorizes(booking, monkeypatch, enabled, accepted):
    monkeypatch.setattr(Config, "TRANSFER_ENABLED", enabled)
    orchestrator = LiveTurnOrchestrator(gestor=SimpleNamespace(servicio=booking.service), logger=lambda *_: None)
    orchestrator.registrar_turno_cliente("Tiene que ser a las 14:30")
    asyncio.run(orchestrator.procesar("ask-transfer", "solicitar_confirmacion_transferencia", {}))
    orchestrator.registrar_turno_asistente("¿Quieres que te pase con el restaurante?")
    orchestrator.registrar_turno_cliente("Sí" if accepted else "No, gracias")
    result = asyncio.run(orchestrator.procesar("transfer", "transferir_a_camarero", {"confirmado_por_cliente": accepted}))
    assert not result["exito"]
    booking.repo.crear_reserva_confirmada.assert_not_called()


def test_integrated_all_candidates_fail_without_inventing_availability(booking, monkeypatch):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    provider = Mock()
    provider.name = "covermanager"
    provider.check_availability.side_effect = ProviderError("timeout", "Timeout")
    booking.service.provider = provider
    result = booking.service.crear_reserva_confirmada(DATE, "14:30", 2, "Ana", "600111222", origen="whatsapp")
    assert result["reason"] == "antelacion_insuficiente"
    assert result["alternatives"] == []
    assert provider.check_availability.call_count == 7
    provider.create_reservation.assert_not_called()
    booking.repo.encontrar_combinacion_mesas_disponibles.assert_not_called()


@pytest.mark.parametrize("operation", ["create", "modify"])
def test_integrated_delay_claiming_operation_rechecks_before_provider_write(booking, monkeypatch, operation):
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    provider = Mock()
    provider.name = "covermanager"
    provider.get_reservation.return_value = booking.reservation
    provider.check_availability.return_value = {"available": True}
    provider.create_reservation.return_value = {"ok": True}
    provider.update_reservation.return_value = {"ok": True}
    provider.capabilities.return_value = ProviderCapabilities(provider_sends_receipts=True)
    booking.service.provider = provider
    def delayed_write(operation, key, command, callback):
        booking.clock[0] += timedelta(seconds=2)
        return callback()
    booking.service._external_write = delayed_write
    if operation == "create":
        result = booking.service.crear_reserva_confirmada(DATE, "15:00", 2, "Ana", "600111222", origen="voz")
        method = provider.create_reservation
    else:
        result = booking.service.modificar_reserva_confirmada("external-id", DATE, "15:00", 2, origen="voz")
        method = provider.update_reservation
    assert result.get("reason") == "antelacion_insuficiente"
    method.assert_not_called()
