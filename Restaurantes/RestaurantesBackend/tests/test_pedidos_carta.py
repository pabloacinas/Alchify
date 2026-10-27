import pytest
from alchify.pedidos.domain import euros_centimos, ProductoEntrada
from alchify.pedidos.conversation import FlujoPedido
from alchify.config import Config


@pytest.mark.parametrize('value,expected', [('', 0), ('0', 0), ('12.50', 1250), ('0.01', 1)])
def test_importes_exactos(value, expected):
    assert euros_centimos(value) == expected


@pytest.mark.parametrize('value', ['-1', 'NaN', 'Infinity', '1,20', '1.001', '1e2'])
def test_minimo_invalido(value):
    with pytest.raises(ValueError):
        euros_centimos(value)


def test_carta_completa_sin_busqueda_ni_truncamiento(monkeypatch):
    monkeypatch.setattr(Config, 'ORDERS_PICKUP_ENABLED', True)
    monkeypatch.setattr('alchify.pedidos.conversation.listar_carta', lambda **_: [
        dict(id=1, nombre='Hamburguesa clásica', aliases=['burger'], precio_centimos=900),
        dict(id=2, nombre='Hamburguesa doble', aliases=[], precio_centimos=1200),
    ])
    result = FlujoPedido().consultar()
    assert result['catalogo_completo'] is True
    assert [x['id'] for x in result['productos']] == [1, 2]


def test_precio_no_acepta_float():
    with pytest.raises(ValueError):
        ProductoEntrada(nombre='Pan', precio_centimos=1.2)
