"""Carta operativa; el contexto documental nunca fija precios de pedidos."""
import json

from sqlalchemy import select, text

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import ProductoPedido
from .domain import PedidoError, ProductoEntrada


def producto_publico(row):
    return {key: getattr(row, key) for key in (
        "id", "nombre", "descripcion", "aliases", "precio_centimos", "activo", "disponible_para_pedidos", "version")}


def listar_carta(*, activos=False, para_pedidos=False, session=None):
    if session is None:
        with get_db_session() as own:
            return listar_carta(activos=activos, para_pedidos=para_pedidos, session=own)
    query = select(ProductoPedido).where(ProductoPedido.restaurant_id == Config.RESTAURANT_ID)
    if activos or para_pedidos:
        query = query.where(ProductoPedido.activo.is_(True))
    if para_pedidos:
        query = query.where(ProductoPedido.disponible_para_pedidos.is_(True))
    return [producto_publico(row) for row in session.scalars(query.order_by(ProductoPedido.nombre, ProductoPedido.id))]


def guardar_producto(data: ProductoEntrada, username: str, producto_id=None):
    with get_db_session() as session:
        before = None
        if producto_id is not None:
            row = session.scalar(select(ProductoPedido).where(
                ProductoPedido.restaurant_id == Config.RESTAURANT_ID, ProductoPedido.id == producto_id,
            ).with_for_update())
            if row is None:
                raise PedidoError("producto_no_encontrado", "El producto no existe.", 404)
            if row.version != data.version:
                raise PedidoError("producto_cambiado", "La carta ha cambiado. Recarga antes de guardar.", 409)
            before = producto_publico(row)
            row.version += 1
        else:
            row = ProductoPedido(restaurant_id=Config.RESTAURANT_ID, version=1)
            session.add(row)
        values = data.model_dump(exclude={"version"})
        # Los clientes anteriores no conocen este campo: editar no cambia su valor.
        if producto_id is not None and "disponible_para_pedidos" not in data.model_fields_set:
            values.pop("disponible_para_pedidos")
        values["aliases"] = list(dict.fromkeys(str(x).strip()[:200] for x in data.aliases if str(x).strip()))
        for key, value in values.items():
            setattr(row, key, value)
        session.flush()
        after = producto_publico(row)
        session.execute(text("""INSERT INTO admin_audit_log
            (username_snapshot,action,entity_type,entity_id,restaurant_id,before_snapshot,after_snapshot)
            VALUES (:username,'pedido.producto_guardado','producto_pedido',:id,:tenant,CAST(:before AS jsonb),CAST(:after AS jsonb))"""),
            {"username": username, "id": str(row.id), "tenant": Config.RESTAURANT_ID,
             "before": json.dumps(before), "after": json.dumps(after, ensure_ascii=False)})
        return after
