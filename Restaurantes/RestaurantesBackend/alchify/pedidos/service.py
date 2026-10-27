"""Reglas compartidas de pedidos. Sin asignación ni disponibilidad de mesas."""
import hashlib
import json
import re
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import Pedido, PedidoLinea, ProductoPedido, NotificationEvent
from alchify.restaurant.runtime import get_restaurant_config
from alchify.restaurant.schedule import is_service_open
from alchify.reservations.validators import validar_nombre_titular
from .domain import PedidoEntrada, PedidoError, dinero, euros_centimos, normalizar_lineas, errores_validacion


def configuracion():
    return {
        "recogida": {"habilitado": Config.ORDERS_PICKUP_ENABLED, "revision_manual": Config.ORDERS_PICKUP_REQUIRE_CONFIRMATION,
                     "aviso_decision": Config.ORDERS_PICKUP_DECISION_MESSAGE_ENABLED, "aviso_final": Config.ORDERS_PICKUP_READY_MESSAGE_ENABLED},
        "domicilio": {"habilitado": Config.ORDERS_DELIVERY_ENABLED, "revision_manual": Config.ORDERS_DELIVERY_REQUIRE_CONFIRMATION,
                      "aviso_decision": Config.ORDERS_DELIVERY_DECISION_MESSAGE_ENABLED, "aviso_final": Config.ORDERS_DELIVERY_DISPATCHED_MESSAGE_ENABLED},
        "minimo_centimos": euros_centimos(Config.ORDERS_MIN_TOTAL_EUR),
    }


def pedidos_habilitados():
    return Config.ALCHIFY_MODE == "complete" and (Config.ORDERS_PICKUP_ENABLED or Config.ORDERS_DELIVERY_ENABLED)


def acciones_pedido(pedido):
    if pedido.estado == "pendiente":
        return ["aceptacion", "rechazo"]
    if pedido.estado == "en_preparacion":
        return ["listo" if pedido.modalidad == "recogida" else "envio"]
    return []


def firma(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


class ServicioPedidos:
    def __init__(self, session=None, clock=None):
        self.session = session
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    @contextmanager
    def _scope(self):
        if self.session is not None:
            yield self.session
        else:
            with get_db_session() as session:
                yield session

    def validar_lineas(self, entrada):
        data = normalizar_lineas(entrada)
        with self._scope() as session:
            ids = {x['producto_id'] for x in data}
            products = {x.id: x for x in session.scalars(select(ProductoPedido).where(
                ProductoPedido.restaurant_id == Config.RESTAURANT_ID,
                ProductoPedido.id.in_(ids)).execution_options(populate_existing=True))}
            rejected = []
            for product_id in sorted(ids):
                product = products.get(product_id)
                reason = ('no_existe' if product is None else 'inactivo' if not product.activo
                          else 'no_habilitado_pedidos' if not product.disponible_para_pedidos else None)
                if reason:
                    rejected.append({'producto_id': product_id, 'motivo': reason,
                                     **({'nombre': product.nombre} if product is not None else {})})
            if rejected:
                names = ', '.join(x.get('nombre', f"ID {x['producto_id']}") for x in rejected)
                raise PedidoError('pedido_producto_no_disponible',
                    f'No están disponibles para pedidos: {names}. Revisa esos productos.', 409,
                    productos_no_disponibles=rejected)
            lines = [dict(producto_id=x['producto_id'], nombre=products[x['producto_id']].nombre,
                cantidad=x['cantidad'], notas=x['notas'], precio_centimos=products[x['producto_id']].precio_centimos,
                importe_centimos=products[x['producto_id']].precio_centimos * x['cantidad'],
                producto_version=products[x['producto_id']].version) for x in data]
        return data, lines

    def validar_admision(self, modalidad=None):
        """Valida nuevas entradas sin exigir comanda ni datos personales."""
        cfg = configuracion()
        if (not pedidos_habilitados() or
                (modalidad in ('recogida', 'domicilio') and not cfg[modalidad]['habilitado'])):
            raise PedidoError("pedido_modalidad_desactivada", "Esta modalidad de pedidos está desactivada.", 409)
        now = self.clock().astimezone(ZoneInfo(get_restaurant_config().timezone))
        if not is_service_open(now.date(), now.time(), "kitchen"):
            raise PedidoError("pedido_cocina_cerrada",
                "Ahora la cocina está cerrada. Solo admitimos pedidos para preparar en el momento; "
                "no podemos tomar ni programar pedidos, ni a domicilio ni para recoger. "
                "Puedes volver a contactar cuando abra la cocina.", 409)

    def preparar(self, entrada):
        self.validar_admision(entrada.get('modalidad') if isinstance(entrada, dict) else None)
        try:
            data = PedidoEntrada.model_validate(entrada).model_dump()
        except ValidationError as error:
            errors = errores_validacion(error)
            raise PedidoError("pedido_datos_invalidos", "Revisa los datos del pedido: " +
                              ', '.join(e['campo'] for e in errors), errores=errors) from error
        cfg = configuracion()
        valid, name = validar_nombre_titular(data["nombre"])
        phone = re.sub(r"\D", "", data["telefono"])
        if phone.startswith("34") and len(phone) == 11:
            phone = phone[2:]
        if not valid or len(phone) != 9 or phone in {"000000000", "123456789", "600000000"}:
            raise PedidoError("pedido_contacto_invalido", "Necesito el nombre real y un teléfono de contacto válido.")
        data.update(nombre=name, telefono=phone)
        if (data["modalidad"] == "domicilio") != (data["direccion"] is not None):
            raise PedidoError("pedido_direccion_invalida", "Indica la dirección completa solo para pedidos a domicilio.")
        data['lineas'], lines = self.validar_lineas(data['lineas'])
        total = sum(x["importe_centimos"] for x in lines)
        if total > 2_147_483_647:
            raise PedidoError("pedido_importe_invalido", "El importe del pedido es demasiado grande.")
        if total < cfg["minimo_centimos"]:
            raise PedidoError("pedido_minimo_insuficiente", f"El pedido suma {dinero(total)} y el mínimo es {dinero(cfg['minimo_centimos'])}. Puedes añadir productos.", 409)
        quote = {"entrada": data, "lineas": lines, "total_centimos": total,
                 "revision_manual": cfg[data["modalidad"]]["revision_manual"], "minimo_centimos": cfg["minimo_centimos"]}
        return {**quote, "firma": firma(quote), "expira": (self.clock() + timedelta(minutes=5)).isoformat()}

    def registrar(self, propuesta, *, operation_key, origen, source_call_id=None):
        if origen not in {"voz", "whatsapp"} or not operation_key or len(operation_key) > 120:
            raise PedidoError("pedido_operacion_invalida", "La operación no es válida.")
        digest = propuesta.get("firma")
        with self._scope() as session:
            previous = session.scalar(select(Pedido).where(Pedido.restaurant_id == Config.RESTAURANT_ID, Pedido.operation_key == operation_key))
            if previous:
                if previous.command_hash != digest:
                    raise PedidoError("pedido_operacion_reutilizada", "La confirmación corresponde a otro contenido.", 409)
                return self._public(session, previous)
            if datetime.fromisoformat(propuesta["expira"]) <= self.clock():
                raise PedidoError("pedido_propuesta_caducada", "El resumen ha caducado. Debemos revisarlo antes de confirmar.", 409)
            ids = sorted({x["producto_id"] for x in propuesta["entrada"]["lineas"]})
            session.scalars(select(ProductoPedido).where(ProductoPedido.restaurant_id == Config.RESTAURANT_ID,
                ProductoPedido.id.in_(ids)).order_by(ProductoPedido.id).with_for_update()
                .execution_options(populate_existing=True)).all()
            current = ServicioPedidos(session, self.clock).preparar(propuesta["entrada"])
            if current["firma"] != digest:
                raise PedidoError("pedido_propuesta_cambiada", "La carta o las condiciones han cambiado. Necesito presentar un resumen nuevo.", 409)
            for _ in range(5):
                try:
                    with session.begin_nested():
                        data = current["entrada"]
                        row = Pedido(restaurant_id=Config.RESTAURANT_ID,
                            referencia="P-" + ''.join(secrets.choice('0123456789') for _ in range(6)),
                            operation_key=operation_key, command_hash=digest, modalidad=data["modalidad"],
                            nombre=data["nombre"], telefono=data["telefono"], direccion=data["direccion"],
                            forma_pago=data["forma_pago"], total_centimos=current["total_centimos"],
                            revision_manual=current["revision_manual"], estado="pendiente" if current["revision_manual"] else "en_preparacion",
                            version=1, origen=origen, source_call_id=source_call_id)
                        session.add(row); session.flush()
                        for index, line in enumerate(current["lineas"]):
                            session.add(PedidoLinea(restaurant_id=Config.RESTAURANT_ID, pedido_id=row.id, posicion=index,
                                **{k: v for k, v in line.items() if k != "producto_version"}))
                        session.flush()
                        self._evento(session, row, "solicitud" if row.estado == "pendiente" else "alta", origen)
                    return self._public(session, row)
                except IntegrityError:
                    existing = session.scalar(select(Pedido).where(Pedido.restaurant_id == Config.RESTAURANT_ID, Pedido.operation_key == operation_key))
                    if existing:
                        if existing.command_hash != digest:
                            raise PedidoError("pedido_operacion_reutilizada", "La confirmación corresponde a otro contenido.", 409)
                        return self._public(session, existing)
            raise PedidoError("pedido_conflicto", "No se pudo registrar el pedido; inténtalo de nuevo.", 409)

    def _public(self, session, row):
        data = {k: getattr(row, k) for k in ("id", "referencia", "modalidad", "nombre", "telefono", "direccion", "forma_pago", "total_centimos", "estado", "revision_manual", "version", "origen", "creado_en", "actualizado_en", "decidido_en", "decidido_por_usuario_id", "finalizado_en")}
        data["creado_en"] = data["creado_en"].isoformat()
        for k in ("actualizado_en", "decidido_en", "finalizado_en"):
            data[k] = data[k].isoformat() if data[k] else None
        data["lineas"] = [{k: getattr(x, k) for k in ("producto_id", "nombre", "cantidad", "precio_centimos", "importe_centimos", "notas")} for x in session.scalars(
            select(PedidoLinea).where(PedidoLinea.restaurant_id == Config.RESTAURANT_ID, PedidoLinea.pedido_id == row.id).order_by(PedidoLinea.posicion))]
        data["acciones"] = acciones_pedido(row)
        return data

    def obtener(self, pedido_id):
        with self._scope() as session:
            row = session.scalar(select(Pedido).where(Pedido.restaurant_id == Config.RESTAURANT_ID, Pedido.id == pedido_id))
            if row is None:
                raise PedidoError("pedido_no_encontrado", "El pedido no existe.", 404)
            return self._public(session, row)

    def listar(self, limit=50, antes_id=None):
        with self._scope() as session:
            query = select(Pedido).where(Pedido.restaurant_id == Config.RESTAURANT_ID)
            if antes_id:
                query = query.where(Pedido.id < antes_id)
            rows = session.scalars(query.order_by(Pedido.id.desc()).limit(limit + 1)).all()
            return {"items": [self._public(session, row) for row in rows[:limit]], "antes_id": rows[limit-1].id if len(rows) > limit else None}

    def actuar(self, pedido_id, accion, version, user_id):
        with self._scope() as session:
            row = session.scalar(select(Pedido).where(Pedido.restaurant_id == Config.RESTAURANT_ID, Pedido.id == pedido_id).with_for_update())
            if row is None:
                raise PedidoError("pedido_no_encontrado", "El pedido no existe.", 404)
            if row.version != version or accion not in acciones_pedido(row):
                raise PedidoError("pedido_cambiado", "El pedido ha cambiado o ya se ha gestionado. Recarga antes de continuar.", 409)
            row.estado = {"aceptacion": "en_preparacion", "rechazo": "rechazado", "listo": "listo_para_recoger", "envio": "enviado"}[accion]
            row.version += 1; row.actualizado_en = self.clock()
            if accion in {"aceptacion", "rechazo"}:
                row.decidido_en, row.decidido_por_usuario_id = self.clock(), user_id
            else:
                row.finalizado_en = self.clock()
            session.flush()
            self._evento(session, row, {"aceptacion": "aceptacion", "rechazo": "rechazo", "listo": "listo_para_recoger", "envio": "enviado"}[accion], "aplicacion")
            return self._public(session, row)

    def _evento(self, session, row, event_type, origin):
        snapshot = self._public(session, row)
        event = NotificationEvent(restaurant_id=Config.RESTAURANT_ID, pedido_id=row.id, event_type=event_type,
            origin=origin, source_call_id=row.source_call_id, snapshot=snapshot, dedup_key=f"pedido:{row.id}:v{row.version}")
        session.add(event); session.flush()
        from alchify.notifications.events import encolar_push
        encolar_push(session, event)
        from alchify.pedidos.messaging import encolar_aviso_pedido
        encolar_aviso_pedido(session, row, event)
