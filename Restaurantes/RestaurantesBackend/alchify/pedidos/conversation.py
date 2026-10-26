"""Adaptador de borradores y propuestas; cada canal conserva su presentación."""
import re
import secrets

from google.genai import types
from alchify.pedidos.carta import buscar_productos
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
Consulta consultar_carta_pedidos para conocer productos y precios vigentes. Los precios
de documentos no autorizan la venta. Si hay coincidencias ambiguas pregunta cuál quiere;
nunca inventes productos, cantidades, precios o notas. Solo elige IDs devueltos por la carta.
Usa preparar_pedido para incorporar datos y obtener un resumen válido del backend.
lineas es la comanda COMPLETA actualizada: conserva lo que no cambió, sin duplicar líneas
por repetir una herramienta. No añadas extras con precio: son productos distintos.
Recaba el nombre explícito como en reservas. El backend aporta teléfono de origen;
solo envía telefono si el cliente dicta otro. No recites el número capturado en llamadas.
Recoge efectivo o tarjeta (siempre pago presencial; a domicilio el repartidor lleva datáfono).
Nunca solicites ni registres datos bancarios, números de tarjeta ni pagos online.
Solo domicilio requiere dirección completa: vía/número, localidad, código postal y piso/puerta
cuando corresponda. Las notas son instrucciones sin sobrecoste, no garantía de prestaciones.
Expón el resumen completo devuelto y espera aceptación en un turno posterior. Ante cualquier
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
            'producto_id':{'type':'integer','description':'ID exacto devuelto por consultar_carta_pedidos'},
            'cantidad':{'type':'integer'}, 'notas':{'type':'string'}}, 'required':['producto_id','cantidad']}},
    }
    return [
        types.FunctionDeclaration(name='consultar_carta_pedidos',description='Consulta carta y precios registrados; busca coincidencias sin seleccionar productos ambiguos.',parameters_json_schema={'type':'object','properties':{'busqueda':{'type':'string'}}}),
        types.FunctionDeclaration(name='preparar_pedido',description='Completa el borrador con datos del cliente y la comanda completa. Valida y prepara un resumen sin registrar nada. Cualquier corrección exige usarla de nuevo.',parameters_json_schema={'type':'object','properties':properties}),
        types.FunctionDeclaration(name='confirmar_pedido',description='Registra únicamente la propuesta de pedido mostrada antes, tras aceptación clara en otro turno y sin correcciones en este turno.',parameters_json_schema={'type':'object','properties':{}}),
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

    def preparar(self, args, *, phone, turn, voz=False):
        # Una corrección invalida la propuesta incluso si la nueva validación falla.
        self.state.pop('propuesta', None); self.state.pop('resultado', None)
        data = dict(self.state.get('datos') or {})
        for key in ('modalidad','nombre','forma_pago','direccion','lineas'):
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
        self.state['datos'] = data
        missing = [x for x in ('modalidad','lineas','nombre','telefono','forma_pago') if not data.get(x)]
        if data.get('modalidad') == 'domicilio':
            address = data.get('direccion') if isinstance(data.get('direccion'), dict) else {}
            missing += ['direccion.'+x for x in ('via_numero','localidad','codigo_postal') if not address.get(x)]
        if missing:
            return {'estado':'pedido_datos_incompletos','datos_faltantes':missing, 'exito':False}
        try:
            quote = self.service.preparar(data)
        except PedidoError as error:
            return {'exito':False,'estado':error.code,'respuesta':error.message}
        proposal = {'id':secrets.token_urlsafe(18), 'cotizacion':quote, 'creada_turno':turn,
                    'presentada':False, 'presentada_turno':turn}
        self.state['propuesta'] = proposal
        return {'estado':'pedido_propuesta_preparada','exito':False,'resumen':resumen_cotizacion(quote,
            telefono_alternativo=self.state.get('telefono_alternativo',False),voz=voz), 'proposal_id':proposal['id']}

    def presentada(self, turn):
        if self.state.get('propuesta'):
            self.state['propuesta'].update(presentada=True, presentada_turno=turn)

    def confirmar(self, *, turn, origen, source_call_id=None):
        proposal = self.state.get('propuesta')
        if not proposal:
            return self.state.get('resultado') or {'exito':False,'estado':'pedido_sin_propuesta','respuesta':'Todavía no hay un resumen de pedido válido para confirmar.'}
        if not proposal['presentada'] or turn <= max(proposal['creada_turno'],proposal['presentada_turno']):
            return {'exito':False,'estado':'pedido_propuesta_no_presentada','respuesta':'Debo mostrar el resumen completo y esperar tu aceptación en otro turno.'}
        try:
            row = self.service.registrar(proposal['cotizacion'], operation_key=proposal['id'], origen=origen, source_call_id=source_call_id)
        except PedidoError as error:
            self.state.pop('propuesta',None)
            return {'exito':False,'estado':error.code,'respuesta':error.message}
        result = {'exito':True,'pedido_id':row['id'],'referencia':row['referencia'],'estado':row['estado'],'total_centimos':row['total_centimos'],
            'respuesta':f"Pedido registrado con referencia {row['referencia']}. " + ('Está pendiente de aceptación del restaurante; todavía no se preparará.' if row['estado']=='pendiente' else 'Está aceptado y en preparación.')}
        self.state.clear(); self.state['resultado'] = result
        return result

    def consultar(self, busqueda=''):
        if not pedidos_habilitados():
            return {'exito':False,'estado':'pedido_modalidad_desactivada'}
        return {'productos':buscar_productos(busqueda,session=self.service.session),
                'aclarar_si_ambiguo':True, 'minimo_centimos':configuracion()['minimo_centimos']}
