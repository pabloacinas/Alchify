from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select, text

from alchify.config import Config
from alchify.database.models import Pedido, NotificationEvent, ProductoPedido
from alchify.pedidos.carta import guardar_producto
from alchify.pedidos.domain import PedidoError, ProductoEntrada
from alchify.pedidos.service import ServicioPedidos


def _pedido_model_response(responses, kwargs):
    """El doble devuelve el identificador que el modelo recibe en el estado público."""
    import json
    response = next(responses)
    for call in response.function_calls:
        if call.name == 'confirmar_pedido':
            instruction = kwargs['contents'][0].parts[0].text
            state, _ = json.JSONDecoder().raw_decode(instruction.split('Estado público: ', 1)[1])
            call.args = {'proposal_id': state['pedido_actual']['propuesta']['proposal_id']}
    return response


@pytest.fixture
def pedidos(db_session, monkeypatch):
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', True)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_ENABLED', True)
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_REQUIRE_CONFIRMATION', True)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_REQUIRE_CONFIRMATION', False)
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'none')
    monkeypatch.setattr(Config, 'ORDERS_MIN_TOTAL_EUR', '0')
    item = guardar_producto(ProductoEntrada(nombre='Hamburguesa clásica', precio_centimos=950, disponible_para_pedidos=True), 'test')
    data = dict(modalidad='recogida', nombre='Ana', telefono='600123456', forma_pago='tarjeta',
                lineas=[dict(producto_id=item['id'], cantidad=2, notas='Sin cebolla')])
    clock = lambda: datetime(2026, 10, 28, 13, 0, tzinfo=timezone.utc)
    # La outbox también comprueba la caducidad de la cotización. Debe usar
    # el mismo instante que el servicio, no la fecha real de ejecución de CI.
    from alchify.pedidos import messaging

    class MessagingClock(datetime):
        @classmethod
        def now(cls, tz=None):
            instant = clock()
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)

    monkeypatch.setattr(messaging, 'datetime', MessagingClock)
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


def test_avisos_agrupan_pedido_y_conservan_historial(pedidos, db_session):
    from alchify.notifications.service import NotificationService
    service, data = pedidos
    row = service.registrar(service.preparar(data), operation_key='inbox', origen='voz')
    notices = NotificationService()
    initial = notices.list(1, limit=30, cursor=None)['items'][0]
    notices.mark_read(1, initial['id'])
    assert service.obtener(row['id'])['estado'] == 'pendiente'
    service.actuar(row['id'], 'aceptacion', 1, 1)
    items = notices.list(1, limit=30, cursor=None)['items']
    assert len(items) == 1
    assert items[0]['datos']['estado'] == 'en_preparacion'
    assert items[0]['entidad_actual']['estado'] == 'en_preparacion'
    assert items[0]['datos']['origen'] == 'voz'
    assert items[0]['origen'] == 'aplicacion'
    assert items[0]['entidad_actual']['acciones'] == ['listo']
    assert len(notices.list(1, limit=30, cursor=None, solo_accionables=True)['items']) == 1
    service.actuar(row['id'], 'listo', 2, 1)
    assert notices.list(1, limit=30, cursor=None, solo_accionables=True)['items'] == []
    final = notices.list(1, limit=30, cursor=None)['items']
    assert len(final) == 1
    assert final[0]['datos']['estado'] == 'listo_para_recoger'
    assert final[0]['entidad_actual']['acciones'] == []
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == 3


@pytest.mark.parametrize('modalidad,manual,accion,estado', [
    ('recogida', True, 'listo', 'listo_para_recoger'),
    ('domicilio', True, 'envio', 'enviado'),
    ('recogida', False, 'listo', 'listo_para_recoger'),
    ('domicilio', False, 'envio', 'enviado'),
    ('recogida', True, 'rechazo', 'rechazado'),
    ('domicilio', True, 'rechazo', 'rechazado'),
])
def test_bandeja_estados_y_lectura_agrupada(pedidos, db_session, monkeypatch, modalidad, manual, accion, estado):
    from alchify.database.models import NotificationRead
    from alchify.notifications.service import NotificationService
    service, data = pedidos
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_REQUIRE_CONFIRMATION', manual)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_REQUIRE_CONFIRMATION', manual)
    data = {**data, 'modalidad': modalidad}
    if modalidad == 'domicilio':
        data['direccion'] = dict(via_numero='Calle Mayor 1', localidad='Oviedo', codigo_postal='33001')
    order = service.registrar(service.preparar(data), operation_key='grouped', origen='whatsapp')
    notices = NotificationService()
    if manual and accion != 'rechazo':
        order = service.actuar(order['id'], 'aceptacion', order['version'], 1)
    opened = notices.list(1, limit=30, cursor=None)['items'][0]
    assert notices.unread_count(1) == 1
    # La actualización llega entre abrir la fila y confirmar su lectura.
    service.actuar(order['id'], accion, order['version'], 1)
    notices.mark_read(1, opened['id'])
    assert notices.unread_count(1) == 1
    current = notices.list(1, limit=30, cursor=None)['items']
    assert len(current) == 1
    assert current[0]['datos']['estado'] == estado
    assert current[0]['datos']['origen'] == 'whatsapp'
    assert not current[0]['leida']
    notices.mark_read(1, current[0]['id'])
    notices.mark_read(1, current[0]['id'])  # lectura idempotente
    assert NotificationService().unread_count(1) == 0
    assert notices.list(1, limit=30, cursor=None)['items'][0]['leida']
    assert db_session.scalar(select(func.count()).select_from(NotificationRead)) == db_session.scalar(
        select(func.count()).select_from(NotificationEvent))


def test_bandeja_filtra_y_agrupa_antes_del_cursor(pedidos, db_session):
    from alchify.notifications.service import NotificationService
    from alchify.database.models import NotificationRead
    service, data = pedidos
    notices = NotificationService()
    first = service.registrar(service.preparar(data), operation_key='first', origen='voz')
    second = service.registrar(service.preparar(data), operation_key='second', origen='whatsapp')
    # Una instantánea histórica de reserva sin entidad conserva sus datos.
    for index, kind in enumerate(('alta', 'modificacion', 'cancelacion')):
        db_session.add(NotificationEvent(restaurant_id=Config.RESTAURANT_ID,
            event_type=kind, origin='voz', snapshot={'nombre': 'Reserva histórica'},
            dedup_key=f'reservation-history:{index}'))
    db_session.commit()
    service.actuar(first['id'], 'aceptacion', 1, 1)
    # Fechas iguales obligan a usar el ID como desempate en agrupación y cursor.
    db_session.execute(text('UPDATE notification_events SET created_at=:at'),
                       {'at': datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc)})
    db_session.commit()
    page = notices.list(1, limit=1, cursor=None, tipo_gestion='pedido')
    assert page['items'][0]['pedido_id'] == first['id']
    assert page['next_cursor']
    rest = notices.list(1, limit=1, cursor=page['next_cursor'], tipo_gestion='pedido')
    assert [item['pedido_id'] for item in rest['items']] == [second['id']]
    assert rest['next_cursor'] is None  # el alta antigua del primero no reaparece
    assert len(notices.list(1, limit=30, cursor=None, tipo_gestion='reserva')['items']) == 3
    assert len(notices.list(1, limit=30, cursor=None)['items']) == 5
    assert notices.unread_count(1, tipo_gestion='reserva') == 3
    assert notices.unread_count(1, tipo_gestion='pedido') == 2
    assert notices.unread_count(1) == 5
    notices.mark_all_read(1)
    assert notices.unread_count(1) == 0
    assert db_session.scalar(select(func.count()).select_from(NotificationRead)) == 6
    service.actuar(first['id'], 'listo', 2, 1)
    assert notices.unread_count(1) == 1
    assert notices.unread_count(1, tipo_gestion='reserva') == 0


def test_bandeja_aislamiento_de_tenant_en_agrupacion_y_lectura(pedidos, db_session):
    from alchify.database.models import Restaurant, NotificationRead
    from alchify.database.engine import SessionLocal
    from alchify.notifications.service import NotificationService
    service, data = pedidos
    service.registrar(service.preparar(data), operation_key='tenant', origen='voz')
    # Otro tenant no puede afectar a la proyección, al conteo ni a la lectura.
    with SessionLocal() as other:
        other.info['restaurant_id'] = 'inbox-other'
        other.merge(Restaurant(id='inbox-other', name='Otro restaurante', assistant_name='Otro',
            contact_email='other@example.test', initial_greeting='Hola', reservation_farewell='Adiós',
            phone_reservation_farewell='Adiós', sms_reservation_template='{codigo}',
            sms_cancellation_message='{nombre}', whatsapp_reservation_template='{codigo}'))
        other.flush()
        event = NotificationEvent(restaurant_id='inbox-other', event_type='alta', origin='voz',
                                  snapshot={}, dedup_key='other')
        other.add(event)
        other.commit()
        foreign_id = event.id
    notices = NotificationService()
    assert notices.unread_count(1) == 1
    assert len(notices.list(1, limit=30, cursor=None)['items']) == 1
    from alchify.reservations.domain import ReservationDomainError
    with pytest.raises(ReservationDomainError):
        notices.mark_read(1, foreign_id)
    assert db_session.scalar(select(func.count()).select_from(NotificationRead)) == 0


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
        early = await orchestrator.procesar('early', 'confirmar_pedido', {'proposal_id':prepared['proposal_id']})
        assert not early['exito']
        orchestrator.registrar_turno_asistente(prepared['resumen'])
        orchestrator.registrar_turno_cliente('Sí, confirmo')
        result = await orchestrator.procesar('confirm', 'confirmar_pedido', {'proposal_id':prepared['proposal_id']})
        duplicate = await orchestrator.procesar('confirm-again', 'confirmar_pedido', {'proposal_id':prepared['proposal_id']})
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
    assert not flow.confirmar(turn=2, origen='voz', proposal_id=corrected['proposal_id'])['exito']
    flow.presentada(2)
    assert flow.confirmar(turn=3, origen='voz', proposal_id=corrected['proposal_id'])['exito']


def test_pedidos_apagados_no_cambian_herramientas_ni_prompt(monkeypatch):
    from alchify.pedidos.conversation import reglas_pedidos, declaraciones_pedidos
    from alchify.voice.live.tools import obtener_herramientas_live
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', False)
    monkeypatch.setattr(Config, 'ORDERS_DELIVERY_ENABLED', False)
    assert reglas_pedidos() == ''
    assert declaraciones_pedidos() == []
    assert 'preparar_pedido' not in [decl.name for tool in obtener_herramientas_live() for decl in tool.function_declarations]


@pytest.mark.parametrize('modalidad', ['recogida', 'domicilio'])
def test_whatsapp_agente_crea_pedido_y_deduplica_confirmacion(pedidos, db_session, monkeypatch, modalidad):
    from types import SimpleNamespace
    from alchify.whatsapp_chatbot.service import WhatsAppChatbotService
    from alchify.database.models import MessageDelivery
    from alchify.notifications.service import NotificationService
    from alchify.pedidos import messaging
    service, data = pedidos
    data = {**data, 'modalidad':modalidad}
    if modalidad == 'domicilio':
        data['direccion'] = dict(via_numero='Calle Mayor 1', localidad='Oviedo', codigo_postal='33001')
    bot = WhatsAppChatbotService(pedido_service=service)
    responses = iter([
        SimpleNamespace(function_calls=[SimpleNamespace(name='preparar_pedido', args={k:v for k,v in data.items() if k != 'telefono'})], candidates=[]),
        SimpleNamespace(function_calls=[SimpleNamespace(name='confirmar_pedido',args={})], candidates=[]),
    ])
    bot._agent._client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kwargs: _pedido_model_response(responses, kwargs)))
    bot._agent._client_is_injected = True
    monkeypatch.setattr(messaging, '_enviar', lambda delivery: dict(ok=True, provider_sid=f'SM-{delivery.id}', channel='whatsapp'))
    before = bot.process_message(phone='whatsapp:+34600123456', body='Quiero un pedido', message_sid='SM-order-prepare')
    assert before['intent'] == 'pedido_propuesta'
    assert before['queued_response']
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 0
    NotificationService().dispatch_pending()
    confirmed = bot.process_message(phone='whatsapp:+34600123456', body='Sí, confirmo', message_sid='SM-order-confirm')
    assert confirmed['intent'] == 'pedido_confirmado'
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 1
    again = bot.process_message(phone='whatsapp:+34600123456', body='Sí, confirmo', message_sid='SM-order-confirm')
    assert again['duplicate']
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 1
    assert db_session.scalar(select(func.count()).select_from(MessageDelivery)) >= 2


def test_whatsapp_aceptacion_automatica_es_un_unico_mensaje(pedidos, db_session, monkeypatch):
    from types import SimpleNamespace
    from alchify.whatsapp_chatbot.service import WhatsAppChatbotService
    from alchify.database.models import MessageDelivery
    from alchify.notifications.service import NotificationService
    from alchify.pedidos import messaging
    service, data = pedidos
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_REQUIRE_CONFIRMATION', False)
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'whatsapp')
    bot = WhatsAppChatbotService(pedido_service=service)
    responses = iter([SimpleNamespace(function_calls=[SimpleNamespace(name='preparar_pedido',args=data)],candidates=[]), SimpleNamespace(function_calls=[SimpleNamespace(name='confirmar_pedido',args={})],candidates=[])])
    bot._agent._client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kwargs: _pedido_model_response(responses, kwargs)))
    bot._agent._client_is_injected = True
    monkeypatch.setattr(messaging, '_enviar', lambda delivery:dict(ok=True,provider_sid=f'SM-{delivery.id}'))
    bot.process_message(phone='600123456',body='Pedido',message_sid='prepare')
    NotificationService().dispatch_pending()
    result = bot.process_message(phone='600123456',body='Confirmo',message_sid='confirm')
    assert result['queued_response']
    # Resumen anterior + aceptación. No hay un segundo acuse con la misma aceptación.
    deliveries = db_session.scalars(select(MessageDelivery).order_by(MessageDelivery.id)).all()
    assert len(deliveries) == 2
    assert deliveries[-1].payload['mensaje'] == 'aceptado'
    assert deliveries[-1].payload['request_sid'] == 'confirm'


def test_whatsapp_resumen_largo_no_se_trunca_y_espera_todos_los_fragmentos(pedidos, db_session, monkeypatch):
    from types import SimpleNamespace
    from alchify.whatsapp_chatbot.service import WhatsAppChatbotService
    from alchify.database.models import MessageDelivery, WhatsAppChatSession
    from alchify.notifications.service import NotificationService
    from alchify.pedidos import messaging
    service, data = pedidos
    data['lineas'] = [dict(producto_id=data['lineas'][0]['producto_id'],cantidad=1,notas=f'Indicaciones {i}: ' + 'x' * 300) for i in range(8)]
    bot = WhatsAppChatbotService(pedido_service=service)
    bot._agent._client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_:SimpleNamespace(function_calls=[SimpleNamespace(name='preparar_pedido',args=data)],candidates=[])))
    bot._agent._client_is_injected = True
    result = bot.process_message(phone='600123456',body='Pedido grande',message_sid='long')
    assert len(result['response']) > 1400 and result['response'].endswith('registrarlo?')
    parts = db_session.scalars(select(MessageDelivery).order_by(MessageDelivery.id)).all()
    assert len(parts) > 1
    chat = db_session.scalar(select(WhatsAppChatSession))
    assert not chat.state['pedido']['propuesta']['presentada']
    monkeypatch.setattr(messaging, '_enviar', lambda delivery:dict(ok=True,provider_sid=f'SM-{delivery.id}'))
    NotificationService().dispatch_pending()
    db_session.expire_all()
    assert db_session.scalar(select(WhatsAppChatSession)).state['pedido']['propuesta']['presentada']


@pytest.mark.parametrize('timeout', [False, True])
def test_callback_anterior_a_respuesta_del_post_no_retrocede(pedidos, db_session, monkeypatch, timeout):
    from alchify.database.engine import get_db_session
    from alchify.database.models import MessageDelivery
    from alchify.notifications.service import NotificationService
    from alchify.pedidos import messaging
    service, data = pedidos
    monkeypatch.setattr(Config, 'MESSAGE_CHANNEL', 'sms')
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_REQUIRE_CONFIRMATION', False)
    service.registrar(service.preparar(data), operation_key='callback-race', origen='voz')
    def send(delivery):
        with get_db_session() as callback_session:
            messaging.registrar_callback(callback_session, delivery.id, delivery.attempts, 'SM-race', 'delivered')
        return dict(ok=False, uncertain=True, error='ReadTimeout') if timeout else dict(ok=True, provider_sid='SM-race', provider_status='queued')
    monkeypatch.setattr(messaging, '_enviar', send)
    NotificationService().dispatch_pending()
    assert db_session.scalar(select(MessageDelivery)).provider_status == 'delivered'


def test_api_pedidos_autenticada_y_versionada(pedidos):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from alchify.api.router import api_router
    from alchify.api.errors import register_exception_handlers
    from alchify.api.dependencies import get_user_context, UserContext
    service, data = pedidos
    row = service.registrar(service.preparar(data), operation_key='api', origen='voz')
    app = FastAPI(); app.include_router(api_router); register_exception_handlers(app)
    client = TestClient(app)
    assert client.get(f"/api/v1/pedidos/{row['id']}").status_code == 401
    app.dependency_overrides[get_user_context] = lambda: UserContext(subject='1', username='staff')
    assert client.get(f"/api/v1/pedidos/{row['id']}").json()['referencia'] == row['referencia']
    accepted = client.post(f"/api/v1/pedidos/{row['id']}/aceptacion", json={'version':1})
    assert accepted.status_code == 200 and accepted.json()['estado'] == 'en_preparacion'
    assert client.post(f"/api/v1/pedidos/{row['id']}/rechazo", json={'version':1}).status_code == 409
    assert client.post('/api/v1/pedidos/carta', json=dict(nombre='Otro tenant',precio_centimos=100,restaurant_id='otro')).status_code == 422


@pytest.mark.parametrize('activo,habilitado', [(True, False), (False, True), (False, False)])
def test_producto_fuera_de_pedidos_no_se_ofrece_ni_se_registra(pedidos, db_session, activo, habilitado):
    from alchify.pedidos.carta import listar_carta
    service, data = pedidos
    quote = service.preparar(data)
    db_session.execute(text("UPDATE productos_pedido SET activo=:activo, disponible_para_pedidos=:habilitado, version=version+1"),
                       dict(activo=activo, habilitado=habilitado))
    db_session.commit()
    assert len(listar_carta()) == 1
    assert listar_carta(para_pedidos=True) == []
    with pytest.raises(PedidoError) as error:
        service.preparar(data)
    assert error.value.code == 'pedido_producto_no_disponible'
    with pytest.raises(PedidoError):
        service.registrar(quote, operation_key='excluded', origen='whatsapp')
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 0
    assert db_session.scalar(select(func.count()).select_from(NotificationEvent)) == 0


def test_carta_compatibilidad_auditoria_version_y_tenant(db_session, monkeypatch):
    import json
    from alchify.pedidos.carta import listar_carta
    item = guardar_producto(ProductoEntrada(nombre='Café', precio_centimos=150), 'staff')
    assert item['activo'] and not item['disponible_para_pedidos']
    assert listar_carta(para_pedidos=True) == []
    enabled = guardar_producto(ProductoEntrada(nombre='Café', precio_centimos=150,
        disponible_para_pedidos=True, version=1), 'staff', item['id'])
    assert enabled['version'] == 2
    legacy = guardar_producto(ProductoEntrada(nombre='Café solo', precio_centimos=160, version=2), 'legacy', item['id'])
    assert legacy['disponible_para_pedidos'] and legacy['version'] == 3
    assert listar_carta(para_pedidos=True)[0]['id'] == item['id']
    disabled = guardar_producto(ProductoEntrada(nombre='Café solo', precio_centimos=160,
        disponible_para_pedidos=False, version=3), 'staff', item['id'])
    legacy_disabled = guardar_producto(ProductoEntrada(nombre='Café solo', precio_centimos=160, version=4), 'legacy', item['id'])
    assert not disabled['disponible_para_pedidos'] and not legacy_disabled['disponible_para_pedidos']
    with pytest.raises(PedidoError) as error:
        guardar_producto(ProductoEntrada(nombre='Cambio obsoleto', precio_centimos=1, version=3), 'staff', item['id'])
    assert error.value.status == 409
    audits = db_session.execute(text("SELECT before_snapshot, after_snapshot FROM admin_audit_log WHERE entity_type='producto_pedido' AND entity_id=:id AND username_snapshot='legacy' ORDER BY id DESC"), {'id':str(item['id'])}).all()
    before, after = audits[0]
    if isinstance(after, str):
        before, after = json.loads(before), json.loads(after)
    assert before['disponible_para_pedidos'] is False and after['disponible_para_pedidos'] is False
    monkeypatch.setattr(Config, 'RESTAURANT_ID', 'otro-restaurante')
    assert listar_carta() == [] and listar_carta(para_pedidos=True) == []
    with pytest.raises(PedidoError) as error:
        guardar_producto(ProductoEntrada(nombre='Ajeno', precio_centimos=1, version=5), 'staff', item['id'])
    assert error.value.status == 404


def test_desmarcar_producto_con_pedido_registrado_conserva_historico_y_gestion(pedidos, db_session):
    service, data = pedidos
    quote = service.preparar(data)
    row = service.registrar(quote, operation_key='history', origen='voz')
    db_session.execute(text("UPDATE productos_pedido SET disponible_para_pedidos=false, nombre='Cambio', precio_centimos=1, version=version+1"))
    db_session.commit()
    assert service.obtener(row['id'])['lineas'] == row['lineas']
    assert service.registrar(quote, operation_key='history', origen='voz')['id'] == row['id']
    assert service.actuar(row['id'], 'aceptacion', 1, 1)['estado'] == 'en_preparacion'


def test_desmarcado_concurrente_bloquea_confirmacion_y_refresca_sesion(pedidos, db_session):
    from threading import Event
    from sqlalchemy import event
    from alchify.database.engine import get_db_session
    service, data = pedidos
    quote = service.preparar(data)
    locked = Event()
    release = Event()
    def disable():
        with get_db_session() as session:
            product = session.scalar(select(ProductoPedido).with_for_update())
            product.disponible_para_pedidos = False
            product.version += 1
            session.flush()
            locked.set()
            assert release.wait(10)
    with ThreadPoolExecutor(max_workers=2) as executor:
        changer = executor.submit(disable)
        assert locked.wait(10)
        # Simular una sesión conversacional que ya había leído el producto.
        with get_db_session() as session:
            cached = session.scalar(select(ProductoPedido))
            assert cached.disponible_para_pedidos
            bound = ServicioPedidos(session=session, clock=service.clock)
            lock_attempted = Event()
            def observe_lock(conn, cursor, statement, parameters, context, executemany):
                if 'FOR UPDATE' in statement and 'productos_pedido' in statement:
                    lock_attempted.set()
            event.listen(session.connection(), 'before_cursor_execute', observe_lock)
            registration = executor.submit(bound.registrar, quote, operation_key='concurrent-disabled', origen='voz')
            try:
                assert lock_attempted.wait(10)
                assert not registration.done()
            finally:
                release.set()
            changer.result(timeout=10)
            with pytest.raises(PedidoError) as error:
                registration.result(timeout=10)
            assert error.value.code == 'pedido_producto_no_disponible'
    assert db_session.scalar(select(func.count()).select_from(Pedido)) == 0



def test_api_carta_expone_indicador_y_conserva_ediciones_anteriores(db_session):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from alchify.api.router import api_router
    from alchify.api.errors import register_exception_handlers
    from alchify.api.dependencies import get_user_context, UserContext
    app = FastAPI()
    app.include_router(api_router)
    register_exception_handlers(app)
    app.dependency_overrides[get_user_context] = lambda: UserContext(subject='1', username='staff')
    client = TestClient(app)
    base = dict(nombre='Agua', precio_centimos=200)
    created = client.post('/api/v1/pedidos/carta', json=base)
    assert created.status_code == 201
    product = created.json()
    assert product['disponible_para_pedidos'] is False
    url = f"/api/v1/pedidos/carta/{product['id']}"
    enabled = client.put(url, json={**base, 'version':1, 'disponible_para_pedidos':True})
    assert enabled.status_code == 200 and enabled.json()['disponible_para_pedidos'] is True
    legacy = client.put(url, json={**base, 'version':2})
    assert legacy.status_code == 200 and legacy.json()['disponible_para_pedidos'] is True
    assert client.get('/api/v1/pedidos/carta').json()['items'][0]['disponible_para_pedidos'] is True
    assert client.put(url, json={**base, 'version':1, 'disponible_para_pedidos':False}).status_code == 409
