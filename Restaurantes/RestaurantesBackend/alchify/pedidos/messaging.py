"""Mensajes de pedidos sobre la outbox compartida y transportes existentes."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from alchify.config import Config
from alchify.database.models import MessageDelivery, NotificationEvent, Pedido, WhatsAppChatSession
from alchify.messaging import sms, whatsapp
from alchify.messaging.service import canal_configurado
from alchify.restaurant.runtime import get_restaurant_config
from .domain import dinero
from .service import configuracion


TEXTOS = {
    ('recogida', 'aceptado'): 'Hola {nombre}, hemos aceptado tu pedido para recoger con referencia {referencia} en {restaurante} y hemos comenzado a prepararlo. El importe total es de {total}. Gracias.',
    ('recogida', 'rechazado'): 'Hola {nombre}, no hemos podido aceptar tu solicitud de pedido para recoger con referencia {referencia} en {restaurante}. El pedido no se preparará. Sentimos las molestias.',
    ('recogida', 'listo'): 'Hola {nombre}, tu pedido con referencia {referencia} en {restaurante} ya está preparado y listo para recoger. Puedes pasar a recogerlo en el establecimiento. Gracias.',
    ('domicilio', 'aceptado'): 'Hola {nombre}, hemos aceptado tu pedido a domicilio con referencia {referencia} en {restaurante} y hemos comenzado a prepararlo. El importe total es de {total}. Gracias.',
    ('domicilio', 'rechazado'): 'Hola {nombre}, no hemos podido aceptar tu solicitud de pedido a domicilio con referencia {referencia} en {restaurante}. El pedido no se preparará. Sentimos las molestias.',
    ('domicilio', 'enviado'): 'Hola {nombre}, tu pedido a domicilio con referencia {referencia} en {restaurante} ha salido para reparto y está en camino a tu dirección. Gracias.',
}


def _kind(row):
    return {'en_preparacion': 'aceptado', 'rechazado': 'rechazado', 'listo_para_recoger': 'listo', 'enviado': 'enviado'}.get(row.estado)


def encolar_aviso_pedido(session, row, event):
    kind, channel = _kind(row), canal_configurado()
    if not kind or not channel:
        return
    cfg = configuracion()[row.modalidad]
    if not cfg['aviso_decision' if kind in {'aceptado', 'rechazado'} else 'aviso_final']:
        return
    payload = {'kind': 'pedido_aviso', 'pedido_id': row.id, 'pedido_version': row.version,
        'modalidad': row.modalidad, 'mensaje': kind, 'telefono': row.telefono,
        'nombre': row.nombre, 'referencia': row.referencia, 'restaurante': get_restaurant_config().name,
        'total': dinero(row.total_centimos)}
    session.add(MessageDelivery(restaurant_id=Config.RESTAURANT_ID, event_id=event.id, channel=channel,
        dedup_key=f'pedido:{row.id}:v{row.version}:aviso', payload=payload))


def fragmentos(text, limit=1200):
    parts = []
    while len(text) > limit:
        boundary = text.rfind('\n', 0, limit)
        if boundary < limit // 2:
            boundary = text.rfind(' ', 0, limit)
        if boundary < 1:
            boundary = limit
        parts.append(text[:boundary]); text = text[boundary:].lstrip('\n ')
    if text:
        parts.append(text)
    return parts


def encolar_respuesta(session, chat, text, message_sid, proposal_id=None):
    parts = fragmentos(text)
    ids = []
    for index, body in enumerate(parts):
        key = f'chat-pedido:{chat.id}:{message_sid or chat.turn_revision}:{index}'
        value = session.execute(insert(MessageDelivery).values(restaurant_id=Config.RESTAURANT_ID,
            chat_session_id=chat.id, channel='whatsapp', dedup_key=key,
            payload={'kind':'pedido_chat', 'telefono':chat.phone_normalized, 'body':body,
                     'proposal_id':proposal_id, 'parte':index, 'partes':len(parts), 'request_sid':message_sid, 'session_phone':chat.phone_normalized}
        ).on_conflict_do_nothing(index_elements=['restaurant_id','dedup_key']).returning(MessageDelivery.id)).scalar_one_or_none()
        if value:
            ids.append(value)
    return ids


def _presentada(session, delivery):
    payload = delivery.payload
    proposal_id = payload.get('proposal_id')
    if not proposal_id or not delivery.chat_session_id:
        return
    session.flush()
    pending = session.scalar(select(MessageDelivery.id).where(MessageDelivery.chat_session_id == delivery.chat_session_id,
        MessageDelivery.payload['proposal_id'].astext == proposal_id, MessageDelivery.status != 'sent').limit(1))
    if pending:
        return
    chat = session.scalar(select(WhatsAppChatSession).where(WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
        WhatsAppChatSession.id == delivery.chat_session_id).with_for_update())
    if chat:
        state = deepcopy(chat.state or {})
        proposal = (state.get('pedido') or {}).get('propuesta') or {}
        if proposal.get('id') == proposal_id:
            proposal['presentada'] = True
            chat.state = state
            chat.turn_revision += 1


def _enviar(delivery):
    payload = delivery.payload
    if payload['kind'] == 'pedido_chat':
        if not Config.WHATSAPP_ENABLED:
            return {'ok':False, 'permanent':True, 'error':'whatsapp_desactivado'}
        return whatsapp._enviar(whatsapp._normalizar_telefono(payload['telefono']), payload['body'],
            delivery_context=(delivery.id, delivery.attempts))
    primary = delivery.channel
    for channel in (primary, 'sms' if primary == 'whatsapp' else 'whatsapp'):
        if not (Config.SMS_ENABLED if channel == 'sms' else Config.WHATSAPP_ENABLED):
            continue
        if channel == 'whatsapp':
            suffix = f"{payload['modalidad'].upper()}_{payload['mensaje'].upper()}"
            sid = getattr(Config, 'TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_' + suffix, '')
            if not sid:
                continue  # Nunca texto proactivo ciego fuera de ventana.
            variables = {'1':payload['nombre'], '2':payload['referencia'], '3':payload['restaurante']}
            if payload['mensaje'] == 'aceptado':
                variables['4'] = payload['total']
            variables = {k: ' '.join(str(v).split()) for k, v in variables.items()}
            result = whatsapp._enviar(whatsapp._normalizar_telefono(payload['telefono']), content_sid=sid,
                content_variables=json.dumps(variables, ensure_ascii=False), delivery_context=(delivery.id, delivery.attempts))
        else:
            result = sms._enviar(sms._normalizar_telefono(payload['telefono']),
                TEXTOS[(payload['modalidad'],payload['mensaje'])].format(**payload), delivery_context=(delivery.id, delivery.attempts))
        if not isinstance(result, dict):
            return {'ok':False, 'uncertain':True, 'error':'resultado_proveedor_invalido'}
        result['channel'] = channel
        if result.get('ok') or result.get('uncertain'):
            return result
        # Solo un rechazo explícito permite probar la vía alternativa.
    return locals().get('result') or {'ok':False, 'permanent':True, 'error':'pedido_canal_no_configurado'}


def entregar(session, delivery):
    """Se reclama como sending antes de llamar a Twilio: un crash no reenvía."""
    payload = dict(delivery.payload)
    if payload['kind'] == 'pedido_aviso':
        row = session.scalar(select(Pedido).where(Pedido.restaurant_id == Config.RESTAURANT_ID,
            Pedido.id == payload['pedido_id']).with_for_update())
        cfg = configuracion()[payload['modalidad']]
        flag = 'aviso_decision' if payload['mensaje'] in {'aceptado','rechazado'} else 'aviso_final'
        if not row or row.version != payload['pedido_version'] or not cfg[flag]:
            delivery.status, delivery.locked_at = 'superseded', None
            return 'dead'
        previous = session.scalar(select(MessageDelivery.id).join(NotificationEvent,
            NotificationEvent.id == MessageDelivery.event_id).where(NotificationEvent.pedido_id == row.id,
                MessageDelivery.id < delivery.id, MessageDelivery.status.in_(('uncertain','sending'))).limit(1))
    else:
        chat = session.scalar(select(WhatsAppChatSession).where(WhatsAppChatSession.restaurant_id == Config.RESTAURANT_ID,
            WhatsAppChatSession.id == delivery.chat_session_id))
        proposal = ((chat.state or {}).get('pedido') or {}).get('propuesta') if chat else None
        if payload.get('proposal_id') and (not proposal or proposal['id'] != payload['proposal_id'] or datetime.fromisoformat(proposal['cotizacion']['expira']) <= datetime.now(timezone.utc)):
            delivery.status, delivery.locked_at = 'superseded', None
            return 'dead'
        previous = session.scalar(select(MessageDelivery.id).where(MessageDelivery.chat_session_id == delivery.chat_session_id,
            MessageDelivery.id < delivery.id, MessageDelivery.status.in_(('pending','retry','sending','uncertain'))).limit(1))
    if previous:
        delivery.status, delivery.locked_at = 'retry', None
        delivery.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=30)
        delivery.attempts -= 1
        return 'retry'
    try:
        result = _enviar(delivery)
    except Exception as error:
        result = {'ok':False, 'uncertain':True, 'error':type(error).__name__}
    # Un callback puede adelantarse a la respuesta del POST. Leer bajo bloqueo
    # antes de aplicar el resultado evita convertir delivered en queued o fallido en enviado.
    session.refresh(delivery, with_for_update=True)
    if delivery.provider_status in {'failed','undelivered'}:
        delivery.status, delivery.locked_at = 'dead', None
        return 'dead'
    if delivery.provider_sid and delivery.provider_status in {'accepted','queued','sending','sent','delivered','read'}:
        result = {**result, 'ok':True, 'provider_sid':delivery.provider_sid, 'provider_status':delivery.provider_status, 'error':None}
    delivery.locked_at = None
    delivery.last_error = result.get('error')
    if result.get('ok'):
        delivery.status = 'sent'
        delivery.provider_sid = result.get('provider_sid')
        if delivery.provider_status not in {'sent','delivered','read'}:
            delivery.provider_status = result.get('provider_status')
        delivery.sent_at = datetime.now(timezone.utc)
        # Conservar channel como identidad lógica; el fallback se registra en payload.
        delivery.payload = {**payload, 'canal_efectivo':result.get('channel', delivery.channel)}
        _presentada(session, delivery)
        return 'sent'
    if result.get('uncertain'):
        delivery.status = 'uncertain'
        return 'dead'
    delivery.status = 'dead' if result.get('permanent') or delivery.attempts >= 6 else 'retry'
    delivery.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=min(3600, 30 * 2 ** max(0, delivery.attempts - 1)))
    return delivery.status


def registrar_callback(session, delivery_id, attempt, sid, status):
    row = session.scalar(select(MessageDelivery).where(MessageDelivery.restaurant_id == Config.RESTAURANT_ID,
        MessageDelivery.id == delivery_id).with_for_update())
    if not row or not row.dedup_key or row.attempts != attempt or (row.provider_sid and row.provider_sid != sid):
        return
    ranks = {'accepted':0,'queued':1,'sending':2,'sent':3,'delivered':4,'read':5}
    previous = row.provider_status or ''
    if previous in {'delivered','read','failed','undelivered'} and (status in {'failed','undelivered'} or ranks.get(status,-1) <= ranks.get(previous,9)):
        return
    if status in ranks and ranks[status] < ranks.get(previous,-1):
        return
    row.provider_sid, row.provider_status = sid, status
    if status in ranks:
        row.status, row.locked_at = 'sent', None
        _presentada(session, row)
    elif status in {'failed','undelivered'}:
        row.status, row.locked_at, row.last_error = 'dead', None, 'proveedor_' + status
