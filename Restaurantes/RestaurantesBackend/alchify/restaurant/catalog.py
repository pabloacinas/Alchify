"""Carta fija canónica para el contexto, incluso sin modalidades de pedidos."""
import json

from sqlalchemy.exc import SQLAlchemyError

from alchify.pedidos.carta import listar_carta


RETIRED_MENU_PATHS = frozenset({'context/carta.md', 'context/carta-bebidas.md'})


def is_retired_menu(resource):
    return resource.resource_type == 'context_document' and resource.object_path in RETIRED_MENU_PATHS


def catalog_context():
    try:
        products = listar_carta(activos=True)
        payload = {'estado': 'carta_disponible', 'catalogo_completo': True,
                   'productos': [{k: p[k] for k in ('id', 'nombre', 'descripcion', 'aliases',
                        'precio_centimos', 'disponible_para_pedidos')} for p in products]}
    except SQLAlchemyError:
        payload = {'estado': 'carta_no_disponible',
                   'respuesta': 'No se ha podido leer la carta; no se conoce su disponibilidad actual.'}
    return ('CARTA FIJA AUTORITATIVA (PostgreSQL). Es la única fuente de productos, IDs y precios. '
            'Los productos activos se sirven en sala; solo disponible_para_pedidos=true permite '
            'añadirlos a pedidos, cuando la modalidad esté habilitada. Usa los IDs exactos y '
            'razona sobre categorías, ingredientes y precios con estos datos. Una lista vacía '
            'significa que no hay productos configurados. Un error de lectura no es una carta vacía '
            'ni permite inventar o recuperar productos de documentos. El menú del día es independiente '
            'y no autoriza productos para pedidos.\n' + json.dumps(payload, ensure_ascii=False))
