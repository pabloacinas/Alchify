"""Regresión de la llamada 403: bloquear antes de recoger datos o proponer mañana."""
import asyncio
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from alchify.config import Config
from alchify.pedidos.conversation import FlujoPedido, reglas_pedidos
from alchify.pedidos.domain import PedidoError
from alchify.pedidos.service import ServicioPedidos
from alchify.voice.live.orchestrator import LiveTurnOrchestrator
from alchify.voice.live.response_policy import correction_after_tool_failure
from alchify.voice.live.session import GeminiLiveSession
from google.genai import types


@pytest.fixture
def admission(monkeypatch):
    monkeypatch.setattr(Config, 'ALCHIFY_MODE', 'complete')
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', True)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_ENABLED', True)
    # Martes cerrado en el calendario de pruebas; el miércoles abre a las 13 locales.
    clock = [datetime(2026, 10, 27, 22, 8, tzinfo=timezone.utc)]
    service = ServicioPedidos(clock=lambda: clock[0])
    return service, clock


@pytest.mark.parametrize('mode', ['recogida', 'domicilio', None])
def test_cierre_tiene_prioridad_sobre_datos_y_productos(admission, mode):
    service, _ = admission
    service.validar_lineas = MagicMock(side_effect=AssertionError('No consultar productos'))
    flow = FlujoPedido(service=service)
    args = {'modalidad': mode, 'lineas': [{'producto_id': 253, 'cantidad': 1}]}
    result = flow.preparar(args, phone='600123456', turn=1)
    assert result['estado'] == 'pedido_cocina_cerrada'
    assert 'datos_faltantes' not in result
    assert 'propuesta' not in flow.state
    assert flow.state == {}  # No incorpora datos personales de una entrada bloqueada.
    service.validar_lineas.assert_not_called()
    with pytest.raises(PedidoError) as error:
        service.preparar({'modalidad': mode})
    assert error.value.code == 'pedido_cocina_cerrada'


@pytest.mark.parametrize('tool', ['validar_fecha_hora_reserva', 'comprobar_disponibilidad'])
def test_llamada_405_pedido_rechazado_sin_borrador_no_bloquea_reserva(admission, monkeypatch, tool):
    service, _ = admission
    orch = LiveTurnOrchestrator(SimpleNamespace())
    orch._pedido_flujo.service = service
    rejected = asyncio.run(orch.procesar('closed', 'preparar_pedido', {'modalidad': 'domicilio'}))
    assert rejected['estado'] == 'pedido_cocina_cerrada'
    assert orch._pedido_flujo.state == {}
    assert not orch._flujo_pedido_activo
    orch.registrar_turno_cliente('¿Y puedo hacer una reserva desde aquí?')
    validator = MagicMock(return_value={'estado': 'fecha_hora_admisible'})
    monkeypatch.setattr('alchify.voice.live.orchestrator.ejecutar_herramienta_live', validator)
    monkeypatch.setattr('alchify.voice.live.orchestrator.validar_fecha_disponibilidad', lambda *a, **kw: None)
    result = asyncio.run(orch.procesar('reserve', tool,
        {'fecha': '2026-10-29', 'hora': '21:30', 'personas': 3, 'ubicacion': '1'}))
    assert result['estado'] == 'fecha_hora_admisible'
    validator.assert_called_once()
    assert orch._pedido_flujo.state == {}


def test_modalidad_desactivada_se_detecta_sin_datos(admission, monkeypatch):
    service, clock = admission
    clock[0] = datetime(2026, 10, 28, 13, tzinfo=timezone.utc)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_ENABLED', False)
    result = FlujoPedido(service=service).preparar({'modalidad': 'domicilio'}, phone='', turn=1)
    assert result['estado'] == 'pedido_modalidad_desactivada'


def test_abierto_continua_recogida_de_datos_y_revalida_al_cerrar(admission):
    service, clock = admission
    flow = FlujoPedido(service=service)
    clock[0] = datetime(2026, 10, 28, 13, tzinfo=timezone.utc)
    result = flow.preparar({'modalidad': 'recogida'}, phone='600123456', turn=1)
    assert result['estado'] == 'pedido_datos_incompletos'
    assert 'nombre' in result['datos_faltantes']
    flow.state['propuesta'] = {'id': 'stale'}
    clock[0] = datetime(2026, 10, 28, 16, tzinfo=timezone.utc)
    result = flow.preparar({'nombre': 'Ana'}, phone='600123456', turn=2)
    assert result['estado'] == 'pedido_cocina_cerrada'
    assert 'propuesta' not in flow.state
    assert 'nombre' not in flow.state['datos']


@pytest.mark.parametrize('channel', ['voz', 'whatsapp'])
def test_inicio_de_pedido_bloqueado_en_ambos_canales(admission, channel):
    service, _ = admission
    if channel == 'voz':
        orch = LiveTurnOrchestrator(SimpleNamespace())
        orch._pedido_flujo.service = service
        result = asyncio.run(orch.procesar('start', 'preparar_pedido', {'modalidad': 'domicilio'}))
    else:
        from alchify.whatsapp_chatbot.service import WhatsAppChatbotService
        chatbot = WhatsAppChatbotService()
        state = {}
        flow = chatbot._pedido_flow(state)
        flow.service = service
        result = chatbot._agent._execute('preparar_pedido', {'modalidad': 'domicilio'},
                                        'Quiero un pedido', '600123456', state, {})
    assert result['estado'] == 'pedido_cocina_cerrada'
    assert 'datos_faltantes' not in result


def test_carta_informa_del_cierre_sin_impedir_consultarla(admission, monkeypatch):
    service, _ = admission
    products = [{'id': 253, 'nombre': 'Pizza'}]
    monkeypatch.setattr('alchify.pedidos.conversation.listar_carta', lambda **_: products)
    result = FlujoPedido(service=service).consultar()
    assert result['productos'] == products
    assert result['estado'] == 'pedido_cocina_cerrada'
    assert result['exito'] is False


@pytest.mark.parametrize('tool', ['validar_fecha_hora_reserva', 'comprobar_disponibilidad'])
def test_validador_reservas_no_autoriza_pedido_ni_borra_borrador(admission, monkeypatch, tool):
    service, clock = admission
    clock[0] = datetime(2026, 10, 28, 13, tzinfo=timezone.utc)
    orch = LiveTurnOrchestrator(SimpleNamespace())
    orch._pedido_flujo.service = service
    asyncio.run(orch.procesar('start', 'preparar_pedido', {'modalidad': 'recogida'}))
    result = asyncio.run(orch.procesar('tomorrow', tool,
                                     {'fecha': '2026-10-29', 'hora': '22:00'}))
    assert result['estado'] == 'pedido_no_programable'
    assert orch._flujo_pedido_activo
    assert orch._pedido_flujo.state['datos']['modalidad'] == 'recogida'
    # Un cambio explícito a reserva sigue siendo posible abandonando el pedido.
    asyncio.run(orch.procesar('abandon', 'abandonar_gestion_pedido', {}))
    assert not orch._flujo_pedido_activo
    validator = MagicMock(return_value={'estado': 'fecha_hora_admisible'})
    monkeypatch.setattr('alchify.voice.live.orchestrator.ejecutar_herramienta_live', validator)
    monkeypatch.setattr('alchify.voice.live.orchestrator.validar_fecha_disponibilidad', lambda *a, **kw: None)
    # Mismos argumentos y turno, distinto id: no reutilizar el rechazo cacheado.
    result = asyncio.run(orch.procesar('reservation', tool,
                                     {'fecha': '2026-10-29', 'hora': '22:00'}))
    assert result['estado'] == 'fecha_hora_admisible'
    validator.assert_called_once()


@pytest.mark.parametrize('status', ['pedido_cocina_cerrada', 'pedido_no_programable'])
def test_bloqueos_operativos_tienen_correccion_especifica(status):
    correction = correction_after_tool_failure('preparar_pedido',
        {'estado': status, 'respuesta': 'Solo pedidos inmediatos.'})
    assert 'No pidas productos ni datos personales' in correction
    assert 'No ofrezcas mañana' in correction
    assert 'No lo describas como un problema técnico' in correction


def test_registro_recomprueba_horario_sin_escribir(admission):
    service, _ = admission
    session = MagicMock()
    session.scalar.return_value = None

    @contextmanager
    def scope():
        yield session

    service._scope = scope
    proposal = {'firma': 'hash', 'expira': '2026-10-28T00:00:00+00:00',
                'entrada': {'modalidad': 'recogida', 'lineas': []}}
    with pytest.raises(PedidoError) as error:
        service.registrar(proposal, operation_key='test', origen='voz')
    assert error.value.code == 'pedido_cocina_cerrada'
    session.add.assert_not_called()


def test_reglas_exigen_admision_y_no_programacion(admission):
    rules = reglas_pedidos()
    assert 'ANTES de pedir productos' in rules
    assert 'Nunca programes pedidos, tampoco con cocina abierta' in rules
    assert 'abandona primero la gestión de pedido' in rules


def test_admision_respeta_excepcion_de_cocina_y_zona_horaria(admission):
    from alchify.restaurant.runtime import ScheduleException, configure_restaurant, get_restaurant_config
    service, clock = admission
    clock[0] = datetime(2026, 10, 28, 12, tzinfo=timezone.utc)  # 13:00 local: abierta.
    service.validar_admision('recogida')
    configure_restaurant(replace(get_restaurant_config(), schedule_exceptions=(
        ScheduleException(date(2026, 10, 28), 'kitchen', True, None, None),)))
    with pytest.raises(PedidoError) as error:
        service.validar_admision('recogida')
    assert error.value.code == 'pedido_cocina_cerrada'


def test_audio_posterior_al_cierre_se_sustituye_por_recuperacion():
    async def run():
        orch = AsyncMock()
        orch.procesar_function_call.return_value = types.FunctionResponse(
            id='closed', name='preparar_pedido',
            response={'exito': False, 'estado': 'pedido_cocina_cerrada', 'respuesta': 'Cocina cerrada.'})
        session = AsyncMock()
        adapter = GeminiLiveSession(None, 'test', None, orchestrator=orch)
        await adapter.procesar_mensaje(session, types.LiveServerMessage(tool_call=types.LiveServerToolCall(
            function_calls=[types.FunctionCall(id='closed', name='preparar_pedido', args={})])))
        heard = []
        await adapter.procesar_mensaje(session, types.LiveServerMessage(server_content=types.LiveServerContent(
            model_turn=types.Content(parts=[types.Part(inline_data=types.Blob(
                data=b'offer tomorrow', mime_type='audio/pcm;rate=24000'))]), turn_complete=True)),
            on_audio=heard.append)
        assert heard == []
        session.send_realtime_input.assert_awaited_once()
        assert 'No ofrezcas mañana' in session.send_realtime_input.await_args.kwargs['text']
    asyncio.run(run())
