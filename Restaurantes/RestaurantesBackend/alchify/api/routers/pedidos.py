"""API operativa de pedidos; identidad fijada por la revisión y el JWT."""
from fastapi import APIRouter, Depends
from alchify.api.dependencies import get_user_context, require_complete_mode
from alchify.pedidos.carta import listar_carta, guardar_producto
from alchify.pedidos.domain import ProductoEntrada

router = APIRouter(prefix="/pedidos", tags=["Pedidos"], dependencies=[Depends(require_complete_mode)])


@router.get("/carta")
def carta(context=Depends(get_user_context)):
    return {"items": listar_carta()}


@router.post("/carta", status_code=201)
def crear_producto(payload: ProductoEntrada, context=Depends(get_user_context)):
    return guardar_producto(payload, context.username)


@router.put("/carta/{producto_id}")
def editar_producto(producto_id: int, payload: ProductoEntrada, context=Depends(get_user_context)):
    return guardar_producto(payload, context.username, producto_id)


from fastapi import Query
from alchify.pedidos.service import ServicioPedidos, configuracion
from alchify.pedidos.domain import AccionPedido


@router.get("/configuracion")
def configuracion_pedidos(context=Depends(get_user_context)):
    return configuracion()


@router.get("")
def lista_pedidos(limit: int = Query(50, ge=1, le=100), antes_id: int | None = None, context=Depends(get_user_context)):
    return ServicioPedidos().listar(limit, antes_id)


@router.get("/{pedido_id}")
def detalle_pedido(pedido_id: int, context=Depends(get_user_context)):
    return ServicioPedidos().obtener(pedido_id)


@router.post("/{pedido_id}/{accion}")
def actuar_pedido(pedido_id: int, accion: str, payload: AccionPedido, context=Depends(get_user_context)):
    result = ServicioPedidos().actuar(pedido_id, accion, payload.version, int(context.subject))
    from alchify.notifications.service import NotificationService
    # Despacho posterior al commit. Su fallo no deshace la gestión registrada.
    try:
        NotificationService().dispatch_pending(limit=20)
    except Exception:
        pass
    return result
