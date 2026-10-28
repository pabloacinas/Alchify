"""Regresiones de las llamadas 395/396 sin sesiones reales de proveedores."""
import asyncio
import json
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from google.genai import types
from sqlalchemy.exc import SQLAlchemyError

from alchify.config import Config
from alchify.pedidos.conversation import FlujoPedido, declaraciones_pedidos
from alchify.voice.live.orchestrator import LiveTurnOrchestrator
from alchify.voice.live.response_wait import LiveResponseTimeout, ResponseWaitBudget
from alchify.voice.live.session import GeminiLiveSession
from test_pedidos import pedidos  # Fixture PostgreSQL compartida por estas regresiones.


@pytest.fixture
def carta(monkeypatch):
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', True)
    monkeypatch.setattr(Config, 'ORDERS_MIN_TOTAL_EUR', '20')
    products = [dict(id=i, nombre=name, descripcion='Para compartir', aliases=[], precio_centimos=price)
                for i, name, price in ((1, 'Croquetas', 1050), (2, 'Tabla de quesos', 1600),
                                       (3, 'Tortos', 950), (4, 'Pan', 200),
                                       (5, 'Ensalada', 1200), (6, 'Calamares', 1300))]
    monkeypatch.setattr('alchify.pedidos.conversation.listar_carta', lambda **_: products)
    return products


@pytest.mark.parametrize('query', ['entrante', 'carne y pescado', 'croquetas, solomillo y merluza', ''])
def test_argumentos_antiguos_reciben_carta_completa(carta, query):
    async def run():
        orch = LiveTurnOrchestrator(SimpleNamespace())
        result = await orch.procesar('catalog', 'consultar_carta_pedidos', {'busqueda': query})
        assert result['catalogo_completo'] is True
        assert result['productos'] == carta
        assert result['minimo_centimos'] == 2000
        assert 'recogida' in result['modalidades_habilitadas']
        # El modelo tiene los seis candidatos, incluyendo el complemento de 9,50 €.
        assert len(result['productos']) == 6
        assert any(p['precio_centimos'] == 2000 - 1050 for p in result['productos'])
    asyncio.run(run())


def test_whatsapp_ignora_busqueda_antigua(carta):
    from alchify.whatsapp_chatbot.service import WhatsAppChatbotService
    service = WhatsAppChatbotService()
    result = service._agent._execute('consultar_carta_pedidos', {'busqueda': 'entrante'},
                                    'Lo más barato', '600123456', {}, {})
    assert result['productos'] == carta


def test_error_de_carta_no_es_una_carta_vacia(carta, monkeypatch):
    def fail(**_):
        raise SQLAlchemyError('database unavailable')
    monkeypatch.setattr('alchify.pedidos.conversation.listar_carta', fail)
    result = FlujoPedido().consultar()
    assert result['estado'] == 'carta_no_disponible'
    assert 'productos' not in result and result['exito'] is False


def test_contratos_sin_busqueda_y_con_identificador_de_confirmacion(carta):
    tools = {t.name: t.parameters_json_schema for t in declaraciones_pedidos()}
    assert tools['consultar_carta_pedidos']['properties'] == {}
    assert tools['confirmar_pedido']['required'] == ['proposal_id']


def test_proyeccion_y_presentacion_no_cambian_con_aclaraciones(pedidos):
    service, data = pedidos
    flow = FlujoPedido(service=service)
    prepared = flow.preparar(data, phone=data['telefono'], turn=1)
    flow.presentada(1)
    flow.presentada(2)  # «Tercero B, ¿es correcto?» no vuelve a presentar la propuesta.
    assert flow.state['propuesta']['presentada_turno'] == 1
    public = flow.estado_publico()
    encoded = json.dumps(public)
    assert data['telefono'] not in encoded
    assert 'firma' not in encoded and 'operation_key' not in encoded
    assert public['propuesta']['proposal_id'] == prepared['proposal_id']
    public['datos']['nombre'] = 'No modificar estado'
    assert flow.state['datos']['nombre'] == data['nombre']
    assert not flow.confirmar(turn=3, origen='voz', proposal_id='obsolete')['exito']
    corrected = flow.preparar({'forma_pago': 'efectivo'}, phone=data['telefono'], turn=3)
    assert flow.state['datos']['nombre'] == data['nombre']
    assert corrected['proposal_id'] != prepared['proposal_id']
    assert not flow.state['propuesta']['presentada']


def test_presupuesto_no_reinicia_y_pausa_herramientas():
    clock = [10.0]
    budget = ResponseWaitBudget(clock=lambda: clock[0])
    budget.start()
    clock[0] += 3
    budget.pause()
    clock[0] += 100
    assert budget.remaining == 5
    budget.resume()
    clock[0] += 2
    assert budget.remaining == 3
    budget.pause(); budget.resume()
    assert budget.remaining == 3
    budget.cancel()
    assert not budget.active


def test_presupuesto_expira_y_no_confunde_una_pausa():
    async def run():
        budget = ResponseWaitBudget(seconds=.01)
        budget.start(); budget.pause()
        watcher = asyncio.create_task(budget.wait_expired())
        await asyncio.sleep(.02)
        assert not watcher.done()
        budget.resume()
        with pytest.raises(LiveResponseTimeout):
            await asyncio.wait_for(watcher, 1)
    asyncio.run(run())


def test_audio_retenido_y_envio_bloqueado_consumen_presupuesto():
    async def run():
        budget = ResponseWaitBudget(seconds=.01)
        budget.start()
        adapter = GeminiLiveSession(None, 'test', None)
        adapter.retener_siguiente_respuesta_para_herramienta()
        delivered = []
        await adapter.procesar_mensaje(AsyncMock(), types.LiveServerMessage(
            server_content=types.LiveServerContent(model_turn=types.Content(parts=[
                types.Part(inline_data=types.Blob(data=b'audio', mime_type='audio/pcm;rate=24000'))]))),
            on_audio=delivered.append)
        assert delivered == []
        with pytest.raises(LiveResponseTimeout):
            await budget.wait_expired()

        budget.start()
        session = AsyncMock()
        blocked = asyncio.Event()
        async def send(**_):
            await blocked.wait()
        session.send_tool_response.side_effect = send
        adapter = GeminiLiveSession(None, 'test', None, orchestrator=AsyncMock())
        adapter.orchestrator.procesar_function_call.return_value = types.FunctionResponse(
            id='read', name='consultar_carta_pedidos', response={'productos': []})
        task = asyncio.create_task(adapter.procesar_mensaje(session, types.LiveServerMessage(
            tool_call=types.LiveServerToolCall(function_calls=[types.FunctionCall(
                id='read', name='consultar_carta_pedidos', args={})]))))
        try:
            with pytest.raises(LiveResponseTimeout):
                await budget.wait_expired()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        assert session.send_tool_response.await_count == 1
    asyncio.run(run())


def test_recuperacion_bloquea_escrituras_y_limpia_audio_anterior():
    async def run():
        orch = AsyncMock()
        adapter = GeminiLiveSession(None, 'test', None, orchestrator=orch)
        adapter._audio_retenido.append(b'old')
        adapter._transcripcion_entrada_pendiente.append('old transcript')
        adapter.reset_for_recovery()
        assert adapter._audio_retenido == [] and adapter._transcripcion_entrada_pendiente == []
        session = AsyncMock()
        await adapter.procesar_mensaje(session, types.LiveServerMessage(tool_call=types.LiveServerToolCall(
            function_calls=[types.FunctionCall(id='write', name='confirmar_pedido', args={'proposal_id': 'p'})])))
        orch.procesar_function_call.assert_not_awaited()
        assert session.send_tool_response.await_args.kwargs['function_responses'].response['estado'] == 'recuperacion_sin_turno_cliente'
    asyncio.run(run())


def test_presupuesto_solo_termina_con_un_frame_reproducible():
    async def run():
        from test_telefonia_live import TestControladorTelefoniaLive
        from alchify.telephony.audio import LiveToTwilioAudio
        c = TestControladorTelefoniaLive().crear_controlador_parcial()
        c._diagnosticar = MagicMock()
        c._codec_salida = LiveToTwilioAudio()
        c._response_wait.start()
        await c._on_audio(b'\0\0' * 240)  # 10 ms: todavía no hay un frame Twilio.
        assert c._response_wait.active and c._salida.empty()
        await c._on_audio(b'\0\0' * 240)
        assert not c._response_wait.active and not c._salida.empty()
    asyncio.run(run())


def test_aviso_local_es_audio_reproducible_sin_proveedor():
    from alchify.telephony.audio import cargar_aviso_error_mulaw, es_silencio_mulaw
    frames = cargar_aviso_error_mulaw()
    assert frames and all(len(x) == 160 for x in frames)
    assert any(not es_silencio_mulaw(x) for x in frames)
    from alchify.telephony import audio
    with wave.open(str(Path(audio.__file__).with_name('assets') / 'error_conexion.wav')) as wav:
        assert wav.getframerate() == 8000 and wav.getnchannels() == 1


@pytest.mark.parametrize('failure_type', ['timeout', 'tool_loop'])
def test_timeout_recupera_una_vez_y_conserva_resultado(pedidos, failure_type):
    async def run():
        from test_telefonia_live import TestControladorTelefoniaLive
        c = TestControladorTelefoniaLive().crear_controlador_parcial()
        c._saludo_dinamico = True
        c._diagnosticar = MagicMock()
        c._enviar_audio_twilio = AsyncMock()
        c.orchestrator = LiveTurnOrchestrator(SimpleNamespace())
        service, data = pedidos
        c.orchestrator._pedido_flujo.service = service
        flow = c.orchestrator._pedido_flujo
        proposal = flow.preparar(data, phone=data['telefono'], turn=1)
        flow.presentada(1)
        registered = flow.confirmar(turn=2, origen='voz', proposal_id=proposal['proposal_id'])
        assert registered['exito']
        c._historial_estado = 'completada'
        c.live = GeminiLiveSession(None, 'test', None, orchestrator=c.orchestrator)
        c.live.session_handle = 'do-not-resume'
        attempts = []
        async def execute(_, number, handle):
            attempts.append((number, handle))
            if number == 0:
                if failure_type == 'tool_loop':
                    from alchify.voice.live.response_wait import LiveToolLoopError
                    raise LiveToolLoopError('repeated failed tool')
                raise LiveResponseTimeout('slow provider')
            assert handle is None and not c.live.allow_mutations
            assert flow.estado_publico()['resultado'] == registered
            await c._on_audio(b'audio')
        c._ejecutar_sesion_live = execute
        await c.ejecutar()
        assert attempts == [(0, None), (1, None)]
        assert c._historial_estado == 'completada'
        assert flow.state['resultado']['pedido_id'] == registered['pedido_id']
    asyncio.run(run())


def test_aviso_final_espera_mark_y_preserva_pedido_registrado():
    async def run():
        from test_telefonia_live import TestControladorTelefoniaLive
        c = TestControladorTelefoniaLive().crear_controlador_parcial()
        c._diagnosticar = MagicMock()
        c._historial_estado = 'completada'
        with patch('alchify.telephony.live.cargar_aviso_error_mulaw', return_value=[b'\xff' * 160]):
            task = asyncio.create_task(c._avisar_fallo_conexion())
            await asyncio.sleep(0)
            assert not task.done() and c.activo
            assert c._salida.qsize() == 2  # audio, seguido de marcador terminal.
            await c.procesar_evento_twilio({'event': 'mark', 'mark': {'name': c._mark_nombre}})
            await task
        assert c._cierre_confirmado and not c.activo
        assert c._historial_estado == 'completada'
    asyncio.run(run())


def test_proveedor_silencioso_agota_recuperacion_y_cancela_ambas_sesiones():
    async def run():
        from test_telefonia_live import TestControladorTelefoniaLive
        c = TestControladorTelefoniaLive().crear_controlador_parcial()
        c._saludo_dinamico = True
        c._diagnosticar = MagicMock()
        c._enviar_audio_twilio = AsyncMock()
        c._avisar_fallo_conexion = AsyncMock()
        c.orchestrator = LiveTurnOrchestrator(SimpleNamespace())
        c.live = GeminiLiveSession(None, 'test', None, orchestrator=c.orchestrator)
        c._response_wait = ResponseWaitBudget(seconds=.01)
        started, cancelled = [], []
        async def stalled(_, number, handle):
            started.append((number, handle))
            if number == 0:
                c._response_wait.start()
                c.live.session_handle = 'stalled-handle'
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.append(number)
        c._ejecutar_sesion_live = stalled
        await asyncio.wait_for(c.ejecutar(), 2)
        assert started == [(0, None), (1, None)]
        assert cancelled == [0, 1]
        c._avisar_fallo_conexion.assert_awaited_once()
        assert not c._response_wait.active
    asyncio.run(run())


def test_recuperacion_espera_escritura_protegida_por_shield():
    async def run():
        from threading import Event
        from test_telefonia_live import TestControladorTelefoniaLive
        c = TestControladorTelefoniaLive().crear_controlador_parcial()
        c._saludo_dinamico = True
        c._diagnosticar = MagicMock()
        c._enviar_audio_twilio = AsyncMock()
        orch = c.orchestrator = LiveTurnOrchestrator(SimpleNamespace())
        c.live = GeminiLiveSession(None, 'test', None, orchestrator=orch)
        began, release = Event(), Event()
        result = {'exito': True, 'pedido_id': 7, 'referencia': 'P-000007', 'estado': 'pendiente'}
        def commit(*_):
            began.set()
            assert release.wait(2)
            orch._pedido_flujo.state['resultado'] = result
            return result
        orch._ejecutar_herramienta_sincrona = MagicMock(side_effect=commit)
        caller = asyncio.create_task(orch.procesar('write-id', 'confirmar_pedido', {'proposal_id': 'p'}))
        assert await asyncio.to_thread(began.wait, 1)
        caller.cancel()
        await asyncio.gather(caller, return_exceptions=True)
        assert not orch._en_curso['write-id'].cancelled()
        class Closed(RuntimeError):
            code = 1011
        async def execute(_, number, handle):
            if number == 0:
                release.set()
                raise Closed('connection lost while committing')
            assert orch._pedido_flujo.estado_publico()['resultado'] == result
            assert c._historial_estado == 'completada'
            await c._on_audio(b'audio')
        c._ejecutar_sesion_live = execute
        try:
            await asyncio.wait_for(c.ejecutar(), 3)
        finally:
            release.set()
        orch._ejecutar_herramienta_sincrona.assert_called_once()
        assert orch._pedido_flujo.state['resultado'] == result
    asyncio.run(run())
