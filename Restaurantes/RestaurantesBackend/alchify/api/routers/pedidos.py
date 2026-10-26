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
