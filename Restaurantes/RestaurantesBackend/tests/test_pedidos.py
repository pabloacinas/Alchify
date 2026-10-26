from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select, text

from alchify.config import Config
from alchify.database.models import Pedido, NotificationEvent, ProductoPedido
from alchify.pedidos.carta import guardar_producto
from alchify.pedidos.domain import PedidoError, ProductoEntrada
from alchify.pedidos.service import ServicioPedidos


@pytest.fixture
def pedidos(db_session, monkeypatch):
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', True)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_ENABLED', True)
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_REQUIRE_CONFIRMATION', True)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_REQUIRE_CONFIRMATION', False)
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'none')
    monkeypatch.setattr(Config, 'ORDERS_MIN_TOTAL_EUR', '0')
    item = guardar_producto(ProductoEntrada(nombre='Hamburguesa clásica', precio_centimos=950), 'test')
    data = dict(modalidad='recogida', nombre='Ana', telefono='600123456', forma_pago='tarjeta',
                lineas=[dict(producto_id=item['id'], cantidad=2, notas='Sin cebolla')])
    clock = lambda: datetime(2026, 10, 28, 13, 0, tzinfo=timezone.utc)
    return ServicioPedidos(clock=clock), data


def test_pedido_idempotente_con_historico_inmutable(pedidos, db_session):
    service, data = pedidos
    quote = service.preparar(data)
    first = service.registrar(quote, operation_key='same', origen='voz')
    again = service.registrar(quote, operation_key='same', origen='voz')
    assert first['id'] == again['id']
    assert first['estado'] == 'pendiente'
    assert first['referencia'].startswith('P-')
    assert first['total_centimos'] == 1900
    assert first['lineas'][0]['notas'] == 'Sin cebolla'
    db_session.execute(text('UPDATE productos_pedido SET nombre=:name, precio_centimos=2000'), {'name':'Otro nombre'})
    db_session.commit()
    assert service.obtener(first['id'])['lineas'][0]['nombre'] == 'Hamburguesa clásica'
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 1
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == 1


def test_minimo_y_cambio_de_carta_exigen_nueva_propuesta(pedidos, db_session, monkeypatch):
    service, data = pedidos
    monkeypatch.setattr(Config, 'ORDERS_MIN_TOTAL_EUR', '20')
    with pytest.raises(PedidoError, match='mínimo'):
        service.preparar(data)
    monkeypatch.setattr(Config, 'ORDERS_MIN_TOTAL_EUR', '19')
    quote = service.preparar(data)
    db_session.execute(text('UPDATE productos_pedido SET precio_centimos=1000,version=version+1'))
    db_session.commit()
    with pytest.raises(PedidoError) as error:
        service.registrar(quote, operation_key='changed', origen='voz')
    assert error.value.code == 'pedido_propuesta_cambiada'
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 0


def test_domicilio_direccion_y_final_correcto(pedidos):
    service, data = pedidos
    data['modalidad'] = 'domicilio'
    with pytest.raises(PedidoError):
        service.preparar(data)
    data['direccion'] = dict(via_numero='Calle Mayor 1', localidad='Oviedo', codigo_postal='33001')
    row = service.registrar(service.preparar(data), operation_key='delivery', origen='whatsapp')
    assert row['estado'] == 'en_preparacion'
    with pytest.raises(PedidoError):
        service.actuar(row['id'], 'listo', row['version'], 1)
    assert service.actuar(row['id'], 'envio', row['version'], 1)['estado'] == 'enviado'


def test_doble_decision_no_duplica_y_modalidad_apagada_no_bloquea_gestion(pedidos, db_session, monkeypatch):
    service, data = pedidos
    row = service.registrar(service.preparar(data), operation_key='manual', origen='voz')
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', False)
    with pytest.raises(PedidoError):
        service.preparar(data)
    accepted = service.actuar(row['id'], 'aceptacion', row['version'], 1)
    with pytest.raises(PedidoError):
        service.actuar(row['id'], 'rechazo', row['version'], 1)
    final = service.actuar(row['id'], 'listo', accepted['version'], 1)
    assert final['estado'] == 'listo_para_recoger'
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == 3


def test_altas_simultaneas_misma_operacion(pedidos, db_session):
    service, data = pedidos
    quote = service.preparar(data)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: service.registrar(quote, operation_key='race', origen='voz'), range(2)))
    assert results[0]['id'] == results[1]['id']
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 1


def test_rollback_del_evento_revierte_todo(pedidos, db_session, monkeypatch):
    service, data = pedidos
    quote = service.preparar(data)
    def broken(*args):
        raise RuntimeError('fallo simulado')
    monkeypatch.setattr(service, '_evento', broken)
    with pytest.raises(RuntimeError):
        service.registrar(quote, operation_key='rollback', origen='voz')
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 0


def test_avisos_historicos_usan_estado_actual_y_solo_ultima_fila_acciona(pedidos):
    from alchify.notifications.service import NotificationService
    service, data = pedidos
    row = service.registrar(service.preparar(data), operation_key='inbox', origen='voz')
    notices = NotificationService()
    initial = notices.list(1, limit=30, cursor=None)['items'][0]
    notices.mark_read(1, initial['id'])
    assert service.obtener(row['id'])['estado'] == 'pendiente'
    service.actuar(row['id'], 'aceptacion', 1, 1)
    items = notices.list(1, limit=30, cursor=None)['items']
    assert items[-1]['datos']['estado'] == 'pendiente'
    assert items[-1]['entidad_actual']['estado'] == 'en_preparacion'
    assert items[-1]['entidad_actual']['acciones'] == []
    assert items[0]['entidad_actual']['acciones'] == ['listo']
    assert len(notices.list(1, limit=30, cursor=None, solo_accionables=True)['items']) == 1
    service.actuar(row['id'], 'listo', 2, 1)
    assert notices.list(1, limit=30, cursor=None, solo_accionables=True)['items'] == []


def test_mensajes_obsoletos_se_suprimen_y_el_final_se_envia_una_vez(pedidos, db_session, monkeypatch):
    from alchify.notifications.service import NotificationService
    from alchify.database.models import MessageDelivery
    from alchify.pedidos import messaging
    service, data = pedidos
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'sms')
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_REQUIRE_CONFIRMATION', False)
    row = service.registrar(service.preparar(data), operation_key='messages', origen='voz')
    service.actuar(row['id'], 'listo', 1, 1)
    sent = []
    def send(delivery):
        sent.append(delivery.payload['mensaje'])
        return dict(ok=True, provider_sid='SM-test', channel='sms')
    monkeypatch.setattr(messaging, '_enviar', send)
    NotificationService().dispatch_pending()
    NotificationService().dispatch_pending()
    assert sent == ['listo']
    assert db_session.scalars(select(MessageDelivery.status).order_by(MessageDelivery.id)).all() == ['superseded','sent']


def test_resultado_incierto_no_se_reenvia_y_callback_no_retrocede(pedidos, db_session, monkeypatch):
    from alchify.notifications.service import NotificationService
    from alchify.database.models import MessageDelivery
    from alchify.pedidos import messaging
    service, data = pedidos
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'sms')
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_REQUIRE_CONFIRMATION', False)
    service.registrar(service.preparar(data), operation_key='uncertain', origen='voz')
    attempts = []
    def send(delivery):
        attempts.append(delivery.id)
        return dict(ok=False, uncertain=True, error='ReadTimeout')
    monkeypatch.setattr(messaging, '_enviar', send)
    NotificationService().dispatch_pending()
    NotificationService().dispatch_pending()
    assert len(attempts) == 1
    row = db_session.scalar(select(MessageDelivery))
    assert row.status == 'uncertain'
    messaging.registrar_callback(db_session, row.id, 1, 'SM-real', 'delivered')
    messaging.registrar_callback(db_session, row.id, 1, 'SM-real', 'queued')
    db_session.commit()
    assert row.status == 'sent'
    assert row.provider_status == 'delivered'


@pytest.mark.parametrize('modalidad,kind', [('recogida','aceptado'),('recogida','rechazado'),('recogida','listo'),('domicilio','aceptado'),('domicilio','rechazado'),('domicilio','enviado')])
def test_plantillas_pedidos_contrato_exacto(modalidad, kind, monkeypatch):
    import json
    from types import SimpleNamespace
    from alchify.pedidos.messaging import _enviar
    monkeypatch.setattr(Config, 'WHATSAPP_ENABLED', True)
    monkeypatch.setattr(Config, f'TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_{modalidad.upper()}_{kind.upper()}', 'HX'+'a'*32)
    calls = []
    def send(*args, **kwargs):
        calls.append(kwargs)
        return dict(ok=True, provider_sid='SM-test')
    monkeypatch.setattr('alchify.pedidos.messaging.whatsapp._enviar', send)
    delivery = SimpleNamespace(id=1, attempts=1, channel='whatsapp', payload=dict(kind='pedido_aviso', modalidad=modalidad, mensaje=kind, nombre='Ana', referencia='P-123456', restaurante='Restaurante', total='19,00 €', telefono='600123456'))
    assert _enviar(delivery)['ok']
    expected = {'1':'Ana','2':'P-123456','3':'Restaurante'}
    if kind == 'aceptado':
        expected['4'] = '19,00 €'
    assert json.loads(calls[0]['content_variables']) == expected


def test_live_pedido_exige_resumen_y_turno_posterior(pedidos, db_session):
    import asyncio
    from types import SimpleNamespace
    from alchify.voice.live.orchestrator import LiveTurnOrchestrator
    service, data = pedidos
    orchestrator = LiveTurnOrchestrator(SimpleNamespace(), telefono_llamante='+34600123456')
    orchestrator._pedido_flujo.service = service
    async def conversation():
        orchestrator.registrar_turno_cliente('Quiero dos hamburguesas para recoger, Ana, tarjeta')
        prepared = await orchestrator.procesar('prepare', 'preparar_pedido', {k:v for k,v in data.items() if k != 'telefono'})
        assert prepared['estado'] == 'pedido_propuesta_preparada'
        assert '600123456' not in prepared['resumen']
        assert '19,00 €' in prepared['resumen']
        early = await orchestrator.procesar('early', 'confirmar_pedido', {})
        assert not early['exito']
        orchestrator.registrar_turno_asistente(prepared['resumen'])
        orchestrator.registrar_turno_cliente('Sí, confirmo')
        result = await orchestrator.procesar('confirm', 'confirmar_pedido', {})
        duplicate = await orchestrator.procesar('confirm-again', 'confirmar_pedido', {})
        assert result == duplicate
        assert result['exito'] and result['estado'] == 'pendiente'
    asyncio.run(conversation())
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 1


def test_correccion_pedido_invalida_resumen_anterior(pedidos):
    from alchify.pedidos.conversation import FlujoPedido
    service, data = pedidos
    flow = FlujoPedido(service=service)
    flow.preparar(data, phone=data['telefono'], turn=1)
    flow.presentada(1)
    corrected = flow.preparar({'forma_pago':'efectivo'}, phone=data['telefono'], turn=2)
    assert 'efectivo' in corrected['resumen']
    assert not flow.confirmar(turn=2, origen='voz')['exito']
    flow.presentada(2)
    assert flow.confirmar(turn=3, origen='voz')['exito']


def test_pedidos_apagados_no_cambian_herramientas_ni_prompt(monkeypatch):
    from alchify.pedidos.conversation import reglas_pedidos, declaraciones_pedidos
    from alchify.voice.live.tools import obtener_herramientas_live
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', False)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_ENABLED', False)
    assert reglas_pedidos() == ''
    assert declaraciones_pedidos() == []
    assert 'preparar_pedido' not in [decl.name for tool in obtener_herramientas_live() for decl in tool.function_declarations]
