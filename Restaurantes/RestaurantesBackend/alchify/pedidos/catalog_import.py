"""Importación administrativa explícita; nunca se ejecuta durante el arranque."""
import json

from sqlalchemy import select, text

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import ProductoPedido, Restaurant
from .domain import ProductoEntrada


def importar_catalogo(manifest, *, username, apply=False, session=None):
    if manifest['restaurant_id'] != Config.RESTAURANT_ID:
        raise ValueError('El catálogo no corresponde a RESTAURANT_ID')
    products = [ProductoEntrada.model_validate(p).model_dump(exclude={'version'})
                for p in manifest['productos']]
    if not products or any(not p['activo'] or p['disponible_para_pedidos'] for p in products):
        raise ValueError('La importación inicial debe estar activa y deshabilitada para pedidos')
    names = [p['nombre'].casefold() for p in products]
    if len(names) != len(set(names)):
        raise ValueError('Nombres duplicados en la importación')
    if session is None:
        with get_db_session() as own:
            return importar_catalogo(manifest, username=username, apply=apply, session=own)
    if apply:
        session.execute(select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID).with_for_update()).scalar_one()
    existing = {}
    for row in session.scalars(select(ProductoPedido).where(ProductoPedido.restaurant_id == Config.RESTAURANT_ID)):
        key = row.nombre.casefold()
        if key in existing:
            raise ValueError(f'Nombre ambiguo en la base de datos: {row.nombre}')
        existing[key] = row
    pending = []
    for product in products:
        old = existing.get(product['nombre'].casefold())
        if old is None:
            pending.append(product)
        elif any(getattr(old, k) != v for k, v in product.items()):
            raise ValueError(f'El producto existente difiere: {product["nombre"]}')
    for product in pending if apply else []:
        row = ProductoPedido(restaurant_id=Config.RESTAURANT_ID, version=1, **product)
        session.add(row)
        session.flush()
        session.execute(text('''INSERT INTO admin_audit_log
            (username_snapshot,action,entity_type,entity_id,restaurant_id,before_snapshot,after_snapshot)
            VALUES (:username,'pedido.catalogo_importado','producto_pedido',:id,:tenant,NULL,CAST(:after AS jsonb))'''),
            {'username':username, 'id':str(row.id), 'tenant':Config.RESTAURANT_ID,
             'after':json.dumps({**product, 'id':row.id, 'source_sha256':manifest['source_sha256']}, ensure_ascii=False)})
    return {'restaurant_id':Config.RESTAURANT_ID, 'aplicado':apply,
            'nuevos':len(pending), 'identicos':len(products)-len(pending)}
