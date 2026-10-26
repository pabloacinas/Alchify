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
