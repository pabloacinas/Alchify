"""Adaptador de borradores y propuestas; cada canal conserva su presentación."""
import re
import secrets
from copy import deepcopy
from sqlalchemy.exc import SQLAlchemyError

from google.genai import types
from alchify.pedidos.carta import listar_carta
from .domain import PedidoError, dinero
from .service import ServicioPedidos, configuracion, pedidos_habilitados

PEDIDO_TOOLS = {'consultar_carta_pedidos', 'preparar_pedido', 'confirmar_pedido', 'abandonar_gestion_pedido'}


def reglas_pedidos():
    if not pedidos_habilitados():
        return ''
    cfg = configuracion()
    modes = ', '.join(mode for mode in ('recogida','domicilio') if cfg[mode]['habilitado'])
    return f'''PEDIDOS (reglas exclusivas de este flujo): distingue reservar mesa de pedir comida.
Modalidades disponibles: {modes}. Mínimo efectivo: {dinero(cfg['minimo_centimos'])}.
Solo pedidos inmediatos dentro del horario de cocina; no pidas fecha, hora, comensales,
zona ni mesas. No apliques antelación o capacidad de reservas a pedidos.
ANTES de pedir productos, nombre, dirección o pago, llama a preparar_pedido con solo
la modalidad conocida (o sin datos si aún no se conoce) para comprobar la admisión actual.
Si devuelve pedido_cocina_cerrada, detén la recogida de datos y explica el cierre.
No ofrezcas mañana, otra hora ni cambiar entre domicilio y recogida para sortearlo,
aunque el cliente insista. No es un error técnico: debe volver a contactar con la cocina abierta.
Nunca programes pedidos, tampoco con cocina abierta: rechaza esa petición y aclara
si desea un pedido inmediato antes de continuar. Los tiempos de preparación no son programación.
No uses validar_fecha_hora_reserva ni comprobar_disponibilidad para autorizar pedidos.
Si el cliente cambia expresamente a reservar mesa, abandona primero la gestión de pedido.
consultar_carta_pedidos entrega la carta COMPLETA habilitada, con nombres, descripciones,
aliases, IDs y precios vigentes en céntimos. La carta estructurada ya está en el contexto;
usa esta herramienta para refrescarla. Razona con esos datos para interpretar categorías,
comparar precios y combinar platos; no necesitas buscar una palabra por cada producto.
Los documentos aportan contexto, pero no autorizan productos ni precios de pedidos.
Si la petición es ambigua, aclárala; solo elige IDs de la carta y no inventes preferencias.
Usa preparar_pedido para incorporar datos y obtener un resumen válido del backend.
lineas es la comanda COMPLETA actualizada: conserva lo que no cambió, sin duplicar líneas
por repetir una herramienta. No añadas extras con precio: son productos distintos.
Recaba el nombre explícito como en reservas. El backend aporta teléfono de origen;
solo envía telefono si el cliente dicta otro. No recites el número capturado en llamadas.
Recoge efectivo o tarjeta (siempre pago presencial; a domicilio el repartidor lleva datáfono).
Nunca solicites ni registres datos bancarios, números de tarjeta ni pagos online.
Solo domicilio requiere dirección completa: vía/número, localidad, código postal y piso/puerta
cuando corresponda. Las notas son instrucciones sin sobrecoste, no garantía de prestaciones.
Expón productos, total, nombre, dirección y pago de la propuesta y espera aceptación del
pedido COMPLETO en un turno posterior. Un asentimiento a una aclaración de un dato no
confirma por sí solo todo el pedido. Usa el proposal_id vigente. Ante cualquier
corrección prepara otro resumen; un «sí, pero cambia…» no confirma el anterior.
La confirmación del cliente autoriza el registro; no equivale a aceptación del restaurante.
Solo tras exito=true comunica referencia y el estado registrado (pendiente o en preparación).
No prometas avisos posteriores, preparación, salida ni tiempos que no consten en el resultado.
Una nueva intención de reserva o pedido descarta la propuesta anterior sin mezclar sus datos.
Después del registro no se ofrecen cambios ni cancelaciones de pedidos; remite al restaurante.
'''


def declaraciones_pedidos():
    if not pedidos_habilitados():
        return []
    properties = {
        'modalidad': {'type':'string','enum':['recogida','domicilio']},
        'nombre': {'type':'string','description':'Nombre concreto dicho por el cliente; nunca inventar.'},
        'telefono': {'type':'string','description':'Solo un teléfono alternativo dictado explícitamente; omitir para usar origen.'},
        'forma_pago': {'type':'string','enum':['efectivo','tarjeta']},
        'direccion': {'type':'object','properties':{key:{'type':'string'} for key in ('via_numero','localidad','codigo_postal','piso_puerta','indicaciones')}},
        'lineas': {'type':'array','items':{'type':'object','properties':{
            'producto_id':{'type':'integer','description':'ID exacto de la carta estructurada del contexto o de consultar_carta_pedidos'},
            'cantidad':{'type':'integer'}, 'notas':{'type':'string'}}, 'required':['producto_id','cantidad']}},
    }
    return [
        types.FunctionDeclaration(name='consultar_carta_pedidos',description='Devuelve la carta completa vigente para pedidos, sin filtros, con descripciones, aliases, precios en céntimos, mínimo y modalidades. Interpreta categorías y compara alternativas usando todos estos datos.',parameters_json_schema={'type':'object','properties':{}}),
        types.FunctionDeclaration(name='preparar_pedido',description='Incorpora solo datos nuevos o corregidos expresamente por el cliente en este turno; omite nombre, dirección u otros datos que no hayan cambiado. Si envías lineas, incluye la comanda completa. Valida y devuelve propuesta estructurada y resumen, sin registrar nada. Una corrección requiere otra propuesta.',parameters_json_schema={'type':'object','properties':properties}),
        types.FunctionDeclaration(name='confirmar_pedido',description='Registra la propuesta vigente, identificada por proposal_id, solo tras aceptación clara del pedido COMPLETO en otro turno. Considera la pregunta anterior: confirmar un dato como la puerta no equivale a aceptar todo el pedido. Ante dudas o correcciones, aclara o prepara otra propuesta.',parameters_json_schema={'type':'object','properties':{'proposal_id':{'type':'string','description':'Identificador exacto de la propuesta pendiente mostrada al cliente.'}},'required':['proposal_id']}),
        types.FunctionDeclaration(name='abandonar_gestion_pedido',description='Descarta el borrador de pedido sin registrar nada.',parameters_json_schema={'type':'object','properties':{}}),
    ]


def resumen_cotizacion(quote, *, telefono_alternativo=False, voz=False):
    data = quote['entrada']
    lines = [f"Pedido {'para recoger' if data['modalidad']=='recogida' else 'a domicilio'} a nombre de {data['nombre']}."]
    for line in quote['lineas']:
        lines.append(f"{line['cantidad']} × {line['nombre']}: {dinero(line['precio_centimos'])} por unidad, {dinero(line['importe_centimos'])}.{(' Notas: '+line['notas']) if line['notas'] else ''}")
    lines += [f"Total: {dinero(quote['total_centimos'])}.", f"Pago presencial: {data['forma_pago']}."]
    if data['direccion']:
        address = data['direccion']
        lines.append('Dirección: ' + ', '.join(str(address[x]) for x in ('via_numero','piso_puerta','codigo_postal','localidad','indicaciones') if address.get(x)) + '.')
        if data['forma_pago'] == 'tarjeta':
            lines.append('El repartidor deberá llevar un datáfono.')
    phone = ' '.join(data['telefono']) if voz and telefono_alternativo else data['telefono']
    lines.append('Teléfono: ' + (phone if telefono_alternativo or not voz else 'el número desde el que llamas') + '.')
    lines.append('El restaurante debe aceptar la solicitud antes de prepararla.' if quote['revision_manual'] else 'Al registrarlo comenzará la preparación.')
    lines.append('¿Confirmas este pedido y sus datos para registrarlo?')
    return '\n'.join(lines)


class FlujoPedido:
    def __init__(self, state=None, service=None):
        self.state = state if state is not None else {}
        self.service = service or ServicioPedidos()

    def estado_publico(self):
        """Hechos compartidos con el modelo; nunca teléfono, firma ni claves de escritura."""
        data = deepcopy(self.state.get('datos') or {})
        data.pop('telefono', None)
        result = {'datos': data}
        if self.state.get('lineas_verificadas'):
            result['lineas'] = deepcopy(self.state['lineas_verificadas'])
        proposal = self.state.get('propuesta')
        if proposal:
            quote = proposal['cotizacion']
            public_data = deepcopy(quote['entrada'])
            public_data.pop('telefono', None)
            result['propuesta'] = {
                'proposal_id': proposal['id'], 'datos': public_data,
                'lineas': [{k: deepcopy(v) for k, v in line.items() if k != 'producto_version'}
                           for line in quote['lineas']],
                'total_centimos': quote['total_centimos'],
                'presentada': proposal['presentada'],
            }
        if self.state.get('resultado'):
            result['resultado'] = deepcopy(self.state['resultado'])
        return result

    def preparar(self, args, *, phone, turn, voz=False):
        # Una corrección invalida la propuesta incluso si la nueva validación falla.
        self.state.pop('propuesta', None); self.state.pop('resultado', None)
        data = dict(self.state.get('datos') or {})
        try:
            self.service.validar_admision(args.get('modalidad', data.get('modalidad')))
        except PedidoError as error:
            return self._error_publico(error)
        for key in ('modalidad','nombre','forma_pago','direccion'):
            if key in args:
                data[key] = {**(data.get('direccion') or {}), **args[key]} if key == 'direccion' and isinstance(args[key], dict) else args[key]
        alternative = re.sub(r'\D','',str(args.get('telefono') or ''))
        if alternative:
            data['telefono'] = alternative
            self.state['telefono_alternativo'] = True
        elif not data.get('telefono'):
            data['telefono'] = phone
        if data.get('modalidad') == 'recogida':
            data.pop('direccion', None)
        candidate = args.get('lineas') if 'lineas' in args else data.get('lineas')
        if candidate is not None or 'lineas' in args:
            try:
                canonical, verified = self.service.validar_lineas(candidate)
                data['lineas'] = canonical
                self.state['lineas_verificadas'] = [
                    {k: v for k, v in line.items() if k != 'producto_version'} for line in verified]
            except PedidoError as error:
                if not self.state.get('lineas_verificadas') or candidate == data.get('lineas'):
                    data.pop('lineas', None)
                    self.state.pop('lineas_verificadas', None)
                self.state['datos'] = data
                return self._error_publico(error)
        self.state['datos'] = data
        missing = [x for x in ('modalidad','lineas','nombre','telefono','forma_pago') if not data.get(x)]
        if data.get('modalidad') == 'domicilio':
            address = data.get('direccion') if isinstance(data.get('direccion'), dict) else {}
            missing += ['direccion.'+x for x in ('via_numero','localidad','codigo_postal') if not address.get(x)]
        if missing:
            return {'estado':'pedido_datos_incompletos','datos_faltantes':missing, 'exito':False,
                    'pedido_actual':self.estado_publico()}
        try:
            quote = self.service.preparar(data)
        except PedidoError as error:
            return self._error_publico(error)
        proposal = {'id':secrets.token_urlsafe(18), 'cotizacion':quote, 'creada_turno':turn,
                    'presentada':False, 'presentada_turno':turn}
        self.state['propuesta'] = proposal
        return {'estado':'pedido_propuesta_preparada','exito':False,'resumen':resumen_cotizacion(quote,
            telefono_alternativo=self.state.get('telefono_alternativo',False),voz=voz),
            'proposal_id':proposal['id'], 'pedido_actual':self.estado_publico()}

    def presentada(self, turn):
        if self.state.get('propuesta') and not self.state['propuesta']['presentada']:
            self.state['propuesta'].update(presentada=True, presentada_turno=turn)

    def _error_publico(self, error):
        return {'exito': False, 'estado': error.code, 'respuesta': error.message,
                **error.details, 'pedido_actual': self.estado_publico()}

    def confirmar(self, *, turn, origen, proposal_id=None, source_call_id=None):
        proposal = self.state.get('propuesta')
        if not proposal:
            return self.state.get('resultado') or {'exito':False,'estado':'pedido_sin_propuesta','respuesta':'Todavía no hay un resumen de pedido válido para confirmar.'}
        if not proposal_id or proposal_id != proposal['id']:
            return {'exito':False,'estado':'pedido_propuesta_no_vigente',
                    'respuesta':'La confirmación debe identificar la propuesta vigente.',
                    'pedido_actual':self.estado_publico()}
        if not proposal['presentada'] or turn <= max(proposal['creada_turno'],proposal['presentada_turno']):
            return {'exito':False,'estado':'pedido_propuesta_no_presentada','respuesta':'Debo mostrar el resumen completo y esperar tu aceptación en otro turno.'}
        try:
            row = self.service.registrar(proposal['cotizacion'], operation_key=proposal['id'], origen=origen, source_call_id=source_call_id)
        except PedidoError as error:
            self.state.pop('propuesta',None)
            return self._error_publico(error)
        result = {'exito':True,'pedido_id':row['id'],'referencia':row['referencia'],'estado':row['estado'],'total_centimos':row['total_centimos'],
            'respuesta':f"Pedido registrado con referencia {row['referencia']}. " + ('Está pendiente de aceptación del restaurante; todavía no se preparará.' if row['estado']=='pendiente' else 'Está aceptado y en preparación.')}
        self.state.clear(); self.state['resultado'] = result
        return result

    def consultar(self):
        if not pedidos_habilitados():
            return {'exito':False,'estado':'pedido_modalidad_desactivada'}
        try:
            products = listar_carta(para_pedidos=True, session=self.service.session)
        except SQLAlchemyError:
            return {'exito':False,'estado':'carta_no_disponible',
                    'respuesta':'No se ha podido consultar la carta. No se conoce su disponibilidad actual.'}
        cfg = configuracion()
        result = {'catalogo_completo':True, 'productos':products,
                'minimo_centimos':cfg['minimo_centimos'],
                'modalidades_habilitadas':[mode for mode in ('recogida','domicilio') if cfg[mode]['habilitado']],
                'pedido_actual':self.estado_publico()}
        # Consultar la carta sigue siendo posible con la cocina cerrada; tomar un pedido no.
        try:
            self.service.validar_admision()
        except PedidoError as error:
            result.update(self._error_publico(error))
        return result
