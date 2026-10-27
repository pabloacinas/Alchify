import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from google.genai import types
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from alchify.config import Config
from alchify.database.models import ProductoPedido
from alchify.pedidos.conversation import FlujoPedido
from alchify.pedidos.domain import PedidoError, normalizar_lineas
from alchify.restaurant import catalog
from alchify.voice.live.response_policy import correction_after_tool_failure
from alchify.voice.live.session import GeminiLiveSession
from test_pedidos import pedidos

# La fixture global evita lecturas incidentales; conservamos la función real.
from alchify.restaurant.catalog import catalog_context as real_catalog_context
from alchify.restaurant.documents import current_documents_context as real_documents_context


def test_catalog_context_includes_disabled_orders_and_excludes_inactive(pedidos, monkeypatch):
    service, data = pedidos
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', False)
    product_id = data['lineas'][0]['producto_id']
    with service._scope() as session:
        row = session.scalar(select(ProductoPedido).where(ProductoPedido.id == product_id))
        row.disponible_para_pedidos = False
    payload = json.loads(real_catalog_context().split('\n', 1)[1])
    assert payload['productos'][0]['id'] == product_id
    assert not payload['productos'][0]['disponible_para_pedidos']
    with service._scope() as session:
        session.scalar(select(ProductoPedido).where(ProductoPedido.id == product_id)).activo = False
    assert json.loads(real_catalog_context().split('\n', 1)[1])['productos'] == []


def test_catalog_error_is_not_empty(monkeypatch):
    def fail(**_):
        raise SQLAlchemyError('offline')
    monkeypatch.setattr(catalog, 'listar_carta', fail)
    payload = json.loads(real_catalog_context().split('\n', 1)[1])
    assert payload['estado'] == 'carta_no_disponible' and 'productos' not in payload


@pytest.mark.parametrize('value', [['not json'], ['[1,2]'], [{'producto_id':1,'cantidad':0}],
                                  [{'producto_id':True,'cantidad':1}], [], [dict(producto_id=1,cantidad=1)] * 101])
def test_invalid_lines_rejected_with_field(value):
    with pytest.raises(PedidoError) as exc:
        normalizar_lineas(value)
    assert exc.value.details['errores'][0]['campo'].startswith('lineas')


def test_call_397_partial_lines_mode_and_payment(pedidos):
    service, data = pedidos
    flow = FlujoPedido(service=service)
    first = flow.preparar({'modalidad':'domicilio', 'lineas':[json.dumps(data['lineas'][0])]},
                         phone=data['telefono'], turn=1)
    assert first['pedido_actual']['lineas'][0]['nombre'] == 'Hamburguesa clásica'
    assert isinstance(flow.state['datos']['lineas'][0], dict)
    changed = flow.preparar({'modalidad':'recogida'}, phone=data['telefono'], turn=2)
    assert changed['datos_faltantes'] == ['nombre','forma_pago']
    flow.preparar({'nombre':'Lucía'}, phone=data['telefono'], turn=3)
    final = flow.preparar({'forma_pago':'tarjeta'}, phone=data['telefono'], turn=4)
    assert final['estado'] == 'pedido_propuesta_preparada'
    assert final['pedido_actual']['datos']['nombre'] == 'Lucía'
    assert 'direccion' not in final['pedido_actual']['datos']


def test_invalid_replacement_keeps_good_lines_and_reports_disabled_product(pedidos):
    service, data = pedidos
    flow = FlujoPedido(service=service)
    flow.preparar(data, phone=data['telefono'], turn=1)
    original = flow.state['datos']['lineas']
    bad = flow.preparar({'lineas':['bad']}, phone=data['telefono'], turn=2)
    assert bad['estado'] == 'pedido_datos_invalidos'
    assert flow.state['datos']['lineas'] == original and 'propuesta' not in flow.state
    with service._scope() as session:
        row = session.scalar(select(ProductoPedido).where(ProductoPedido.id == original[0]['producto_id']))
        row.nombre = 'Verdejo (copa)'
        row.disponible_para_pedidos = False
    error = flow.preparar({}, phone=data['telefono'], turn=3)
    assert error['productos_no_disponibles'][0]['nombre'] == 'Verdejo (copa)'
    assert error['productos_no_disponibles'][0]['motivo'] == 'no_habilitado_pedidos'
    assert 'lineas' not in flow.state['datos']
    assert 'Verdejo (copa)' in error['respuesta']


def test_unknown_id_does_not_expose_name(pedidos):
    service, data = pedidos
    error = FlujoPedido(service=service).preparar({'lineas':[{'producto_id':99999999,'cantidad':1}]},
                                                 phone=data['telefono'], turn=1)
    assert error['productos_no_disponibles'] == [{'producto_id':99999999,'motivo':'no_existe'}]


def test_other_tenant_product_is_unknown(pedidos, monkeypatch):
    service, data = pedidos
    product_id = data['lineas'][0]['producto_id']
    monkeypatch.setattr(Config, 'RESTAURANT_ID', 'otro-restaurante')
    with pytest.raises(PedidoError) as exc:
        service.validar_lineas([{'producto_id':product_id,'cantidad':1}])
    assert exc.value.details['productos_no_disponibles'] == [{'producto_id':product_id,'motivo':'no_existe'}]


@pytest.mark.parametrize('product_id,name', [(44,'Verdejo (copa)'),(56,'Sangría de vino'),(57,'Sangría de sidra')])
def test_call_397_rejected_ids_have_specific_names(pedidos, product_id, name):
    from unittest.mock import MagicMock
    from alchify.pedidos.service import ServicioPedidos
    session = MagicMock()
    session.scalars.return_value = [SimpleNamespace(id=product_id,nombre=name,activo=True,disponible_para_pedidos=False)]
    service, _ = pedidos
    flow = FlujoPedido(service=ServicioPedidos(session=session, clock=service.clock))
    error = flow.preparar({'lineas':[json.dumps({'producto_id':product_id,'cantidad':1})]},phone='600123456',turn=1)
    assert error['productos_no_disponibles'] == [{'producto_id':product_id,'nombre':name,'motivo':'no_habilitado_pedidos'}]
    assert name in error['respuesta'] and 'lineas' not in error['pedido_actual']['datos']


def test_whatsapp_catalog_survives_document_truncation(monkeypatch):
    from alchify.restaurant import documents
    from alchify.whatsapp_chatbot.service import WhatsAppChatbotService
    from alchify.whatsapp_chatbot.contracts import MAX_CONTEXT_CHARS
    monkeypatch.setattr(documents, 'current_documents_context', lambda: 'x' * (MAX_CONTEXT_CHARS + 1000))
    monkeypatch.setattr(catalog, 'catalog_context', lambda: 'LAST-CATALOG-PRODUCT')
    instruction = WhatsAppChatbotService()._agent._instruction('carta', {}, [])
    assert 'LAST-CATALOG-PRODUCT' in instruction
    assert 'x' * (MAX_CONTEXT_CHARS + 1) not in instruction


def test_retired_menu_filter_preserves_daily_menu():
    for path in ['context/carta.md','context/carta-bebidas.md']:
        assert catalog.is_retired_menu(SimpleNamespace(resource_type='context_document',object_path=path))
    assert not catalog.is_retired_menu(SimpleNamespace(resource_type='context_document',object_path='context/menu_del_dia.md'))


def test_documents_refresh_does_not_read_retired_required_menu(monkeypatch):
    from contextlib import contextmanager
    from alchify.restaurant import documents
    @contextmanager
    def scope():
        yield object()
    rows = [SimpleNamespace(id=i,resource_type='context_document',object_path=path,
                            sha256=None,content_type='text/markdown',sort_order=i,required=True)
            for i,path in enumerate(['context/carta.md','context/carta-bebidas.md','context/menu_del_dia.md'])]
    read = []
    def reader(path):
        read.append(path)
        assert path == 'context/menu_del_dia.md'
        return b'Daily menu'
    monkeypatch.setattr(documents,'get_db_session',scope)
    monkeypatch.setattr(documents,'_document_rows',lambda *_,**__:rows)
    monkeypatch.setattr(documents,'_resource_reader',lambda:reader)
    monkeypatch.setattr(documents,'_cache_key',None)
    assert real_documents_context() == 'Daily menu'
    assert read == ['context/menu_del_dia.md']


def test_order_error_audio_does_not_start_corrective_round():
    async def run():
        result = {'exito':False,'estado':'pedido_producto_no_disponible','respuesta':'Verdejo no disponible'}
        assert correction_after_tool_failure('preparar_pedido', result) is None
        orch = AsyncMock()
        orch.procesar_function_call.return_value = types.FunctionResponse(id='p',name='preparar_pedido',response=result)
        session = AsyncMock()
        adapter = GeminiLiveSession(None,'test',None,orchestrator=orch)
        await adapter.procesar_mensaje(session, types.LiveServerMessage(tool_call=types.LiveServerToolCall(
            function_calls=[types.FunctionCall(id='p',name='preparar_pedido',args={})])))
        heard = []
        await adapter.procesar_mensaje(session, types.LiveServerMessage(server_content=types.LiveServerContent(
            model_turn=types.Content(parts=[types.Part(inline_data=types.Blob(data=b'explanation',mime_type='audio/pcm;rate=24000'))]),turn_complete=True)),on_audio=heard.append)
        assert heard == [b'explanation']
        session.send_realtime_input.assert_not_awaited()
    asyncio.run(run())


def test_failed_order_confirmation_keeps_critical_audio_protection():
    result = {'exito':False,'estado':'pedido_propuesta_no_vigente','respuesta':'Propuesta anterior'}
    correction = correction_after_tool_failure('confirmar_pedido',result)
    assert 'No se ha registrado' in correction and 'Propuesta anterior' in correction
    assert correction_after_tool_failure('confirmar_pedido',{'exito':True,'referencia':'P-1'}) is None


def test_import_is_atomic_idempotent_and_audited(db_session):
    from alchify.pedidos.catalog_import import importar_catalogo
    from sqlalchemy import text
    manifest = {'restaurant_id':Config.RESTAURANT_ID,'source_sha256':'a'*64,'productos':[
        dict(nombre='Nueva hamburguesa 350 g',descripcion='Ternera',aliases=[],precio_centimos=1790,
             activo=True,disponible_para_pedidos=False)]}
    assert importar_catalogo(manifest, username='test', session=db_session)['nuevos'] == 1
    assert not db_session.scalar(select(ProductoPedido))
    assert importar_catalogo(manifest, username='test', apply=True, session=db_session)['nuevos'] == 1
    assert importar_catalogo(manifest, username='test', apply=True, session=db_session)['identicos'] == 1
    assert db_session.scalar(text("SELECT count(*) FROM admin_audit_log WHERE action='pedido.catalogo_importado'")) == 1
    manifest['productos'] = [dict(manifest['productos'][0],nombre='Otra'),
                            dict(manifest['productos'][0],precio_centimos=1)]
    with pytest.raises(ValueError, match='difiere'):
        importar_catalogo(manifest, username='test', apply=True, session=db_session)
    assert len(db_session.scalars(select(ProductoPedido)).all()) == 1
    with pytest.raises(ValueError, match='RESTAURANT_ID'):
        importar_catalogo(dict(manifest,restaurant_id='another'),username='test',session=db_session)


def test_caprichos_import_files_preserve_variants():
    from pathlib import Path
    for name in ['caprichos-oviedo','caprichos-salinas']:
        manifest = json.loads((Path(__file__).parents[1]/'data/catalogs'/f'{name}.json').read_text(encoding='utf-8'))
        products = {p['nombre']:p for p in manifest['productos']}
        assert len(products) == 73
        assert products['Hamburguesa Caprichos 350 g']['precio_centimos'] == 1790
        assert products['Hamburguesa de Pimientos 500 g']['precio_centimos'] == 2000
        assert 'Hamburguesa Bestial 200 g' not in products
        assert not any(p['disponible_para_pedidos'] or p['precio_centimos'] <= 0 for p in products.values())


def test_active_workflow_target_is_explicit(tmp_path):
    from pathlib import Path
    import os
    import re
    import shutil
    import subprocess
    source = (Path(__file__).parents[3]/'.github/workflows/deploy-backend.yml').read_text(encoding='utf-8')
    assert "inputs.target || 'active'" in source
    block = re.search(r'- name: Select Cloud Run services.*?        run: \|\n(.*?)\n      - name:',source,re.S).group(1)
    script = '\n'.join(line[10:] for line in block.splitlines())
    # La selección consulta el alta de Artesa; nunca necesita credenciales reales en un test.
    script = 'gcloud() { printf \'%s\\n\' \'{"spec":{"template":{"metadata":{"annotations":{}}}}}\'; }\n' + script
    bash = 'C:/Program Files/Git/bin/bash.exe' if os.name == 'nt' else shutil.which('bash')
    output = tmp_path/'env'
    subprocess.run([bash,'-c',script],env={**os.environ,'REQUESTED_TARGET':'active',
        'PROJECT_ID':'synthetic','REGION':'test','GITHUB_ENV':output.as_posix()},check=True,capture_output=True)
    assert output.read_text().strip() == 'SERVICES=alchify-alchi-burger alchify-caprichos-oviedo alchify-caprichos-salinas alchify-artesa-ferrol'
