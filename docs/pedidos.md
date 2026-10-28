# Pedidos de restaurantes

Funcionalidad implementada para `ALCHIFY_MODE=complete`, revisada el 27 de octubre
de 2026. Voz y chatbot WhatsApp permiten consultar, completar y confirmar pedidos
inmediatos. El modo integrado obsoleto no forma parte de esta funcionalidad.

## Carta y validación

La carta fija es exclusivamente la tabla `productos_pedido`. El modelo recibe
todos los productos activos con sus IDs, precios y disponibilidad desde el inicio
de la conversación; WhatsApp refresca esa información por turno y voz durante
una recuperación. Los documentos antiguos de carta fija y bebidas se retiran del
contexto. El menú del día conserva su edición independiente. Véase
[transición y pruebas de aceptación](carta-canonica-2026-10-27.md).

La carta se mantiene en **Aplicación del personal → Ajustes → Carta**. También
puede cargarse administrativamente con aislamiento y auditoría. El bootstrap y
los documentos de contexto no crean productos. Se puede guardar toda la carta:
un producto se ofrece para pedidos solo si `activo` y `disponible_para_pedidos`
son verdaderos. Los nuevos empiezan desmarcados para pedidos; las filas anteriores
a la migración del indicador conservan su disponibilidad previa.

Precio final en céntimos, cantidades enteras y notas por línea. Variantes con
precio distinto son productos diferentes. `consultar_carta_pedidos` entrega el
catálogo completo habilitado, sin filtros ni límite de cinco coincidencias, con
IDs, descripciones, aliases, precios en céntimos, mínimo y modalidades disponibles.
El modelo interpreta categorías, compara precios y combina platos usando estos
datos; no se mantiene un clasificador gastronómico ni un buscador aproximado.
Los argumentos antiguos de búsqueda se ignoran en voz y WhatsApp. Una carta vacía
se distingue de un error de lectura, que devuelve `carta_no_disponible`.
Las líneas se validan aunque falten nombre o pago; las representaciones JSON
válidas se convierten en objetos antes de guardarlas. Los errores identifican
productos rechazados y campos inválidos y conservan el estado público. No se
genera otra respuesta interna automáticamente para errores recuperables.
Un fallo de confirmación de registro conserva la protección correctiva de audio.
El backend valida
IDs y precios, calcula el importe y vuelve a comprobar la carta al registrar.
Un cambio relevante invalida la propuesta; no se inventan productos ni importes.

Las líneas guardan nombres y precios históricos. Editar/desactivar un producto
no altera pedidos registrados. No hay stock, modificadores con sobrecoste,
suplemento de reparto, pago online ni captura de datos bancarios.

## Datos, confirmación y estados

Datos comunes: modalidad `recogida|domicilio`, nombre, teléfono, comanda, pago
`efectivo|tarjeta` y referencia. Se reutiliza el número de origen/remitente y se
permite contacto alternativo explícito. Solo domicilio exige dirección con
vía/número, localidad y código postal; piso/puerta e indicaciones son opcionales.
Tarjeta es pago presencial; en domicilio se indica datáfono al repartidor.

Se admiten solo pedidos inmediatos dentro del horario de cocina estructurado y
sus excepciones. No se asignan mesas ni se heredan comensales, duración, aforo o
antelación de reservas. Una excepción de cocina también afecta al calendario de
reservas. El cierre de cocina no impide gestionar pedidos previamente registrados.

Antes de pedir comanda o datos personales, el asistente usa `preparar_pedido`
con la modalidad conocida para validar la admisión. El mismo control de modalidad
y cocina se ejecuta antes de devolver datos pendientes y se mantiene al registrar.
Consultar la carta sigue siendo posible con cocina cerrada, pero su resultado
incluye `pedido_cocina_cerrada`: no autoriza tomar un pedido ni programarlo.
La recuperación de voz explica el cierre sin pedir más datos ni ofrecer mañana,
otra hora o cambiar de modalidad. Los pedidos nunca usan el validador de fechas
de reservas; durante un pedido devuelve `pedido_no_programable` sin borrar su
borrador. Para cambiar expresamente a una reserva, se abandona primero el pedido.
Un rechazo inicial sin borrador no mantiene activa la gestión de pedido ni
bloquea las herramientas de reservas. Si ya hay datos de un pedido, se conservan
hasta abandonarlo expresamente; el cierre sigue sin permitir programar pedidos.
Al abandonar un pedido, una consulta de reservas con los mismos argumentos en
ese turno no reutiliza un rechazo de disponibilidad del modo pedido anterior.

El cliente recibe un resumen con productos, cantidades, precios, total y datos;
confirma en un turno posterior. Correcciones requieren nueva propuesta y aceptación.
La propuesta caduca a los cinco minutos. Solo una operación exitosa permite
anunciar referencia y estado. Los borradores de reserva y pedido no se mezclan.

Voz y WhatsApp comparten `pedido_actual`: datos recogidos, propuesta estructurada
con `proposal_id`, líneas, total y resultado registrado cuando existe. La
proyección excluye teléfono técnico, firmas y claves internas. Las actualizaciones
son parciales: se envían solo datos nuevos o corregidos; `lineas`, si aparece,
representa la comanda completa. El resumen previo incluye nombre, dirección y pago.
`confirmar_pedido` exige el identificador de la propuesta vigente. Su presentación
se marca una sola vez: aclarar la puerta no vuelve a presentar el pedido. El
modelo interpreta si el cliente acepta el conjunto según la pregunta anterior;
no hay reconocimiento de frases mediante expresiones regulares.

La llamada puede recuperar una sesión de voz bloqueada conservando borrador,
propuesta y resultado registrado. Nunca se reenvía automáticamente una operación
de registro. Véase el apartado de recuperación del README del backend.

| Modalidad | Con revisión manual | Sin revisión manual | Final operativo |
|---|---|---|---|
| Recogida | `pendiente` | `en_preparacion` | `listo_para_recoger` |
| Domicilio | `pendiente` | `en_preparacion` | `enviado` |

El restaurante acepta una pendiente para comenzar preparación o la rechaza.
No hay estados recogido/entregado. La referencia existe incluso si se rechaza.
No hay edición ni cancelación conversacional tras el registro. Bloqueos, versión
y clave de operación protegen transiciones, doble pulsación y reintentos.

## Aplicación y API

Avisos contiene los filtros **Todos**, **Reservas** y **Pedidos**. Cada pedido
aparece una sola vez con el estado vigente, ordenado por el último aviso. La
fecha se muestra en la cabecera derecha; debajo figuran nombre, modalidad,
importe, código, origen original y teléfono. Las reservas conservan sus eventos
separados y comparten la misma estructura visual. Las acciones se integran en
la fila: Aceptar/Rechazar o Marcar listo/enviado; leer no realiza esas acciones.
El historial de eventos y sus snapshots permanece íntegro en la base de datos.

`GET /api/v1/notificaciones` agrupa por pedido antes de aplicar el cursor y el
límite. Admite `tipo_gestion=reserva|pedido`; omitirlo devuelve Todos. El mismo
filtro está disponible en `GET /api/v1/notificaciones/conteo`: los pedidos
cuentan una vez según la lectura de su último evento, las reservas por aviso.
`solo_accionables` sigue disponible para clientes anteriores. El cursor conserva
su formato de fecha/ID. La aplicación combina páginas por ID de pedido y
descarta respuestas obsoletas al cambiar de filtro o refrescar.

`POST /api/v1/notificaciones/{id}/lectura` marca, para un pedido, sus eventos
hasta el aviso indicado; las actualizaciones posteriores siguen sin leer.
Para reservas solo marca ese aviso. La lectura es idempotente y compartida
por la cuenta. `lectura-todas` sigue siendo global. El contador lateral es
global y el de la lista corresponde al filtro, incluyendo páginas no cargadas.
Esta presentación no requiere migración: publicar backend antes de la app.
La aceptación de reservas desde Avisos conserva disponibilidad y el rechazo
requiere motivo. La ficha de pedido destaca comanda, total, contacto y recorrido.

API autenticada del tenant: `GET/POST /api/v1/pedidos/carta`,
`PUT /api/v1/pedidos/carta/{producto_id}`, `GET /pedidos/configuracion`,
`GET /pedidos`, `GET /pedidos/{id}` y `POST /pedidos/{id}/{accion}`, todos bajo
`/api/v1`. Las acciones son `aceptacion`, `rechazo`, `listo`, `envio` y requieren
versión. No hay POST público de alta que evite la confirmación conversacional.
Una edición de producto desde cliente antiguo que omite el indicador conserva
su valor; un alta sin campo queda desmarcada.

## Configuración y controles del administrador

**Configuración → Variables de entorno de Cloud Run → servicio → Pedidos**.
Actualizar desde Google Cloud, editar y usar **Guardar y desplegar**. Hay 15
entradas: nueve políticas y seis SID. [Catálogo](environment-catalog.md).

- Activación por modalidad: `ORDERS_PICKUP_ENABLED`, `ORDERS_DELIVERY_ENABLED`.
- Revisión del restaurante: `ORDERS_PICKUP_REQUIRE_CONFIRMATION`,
  `ORDERS_DELIVERY_REQUIRE_CONFIRMATION`.
- Aceptación/rechazo manual o automático: `ORDERS_PICKUP_DECISION_MESSAGE_ENABLED`,
  `ORDERS_DELIVERY_DECISION_MESSAGE_ENABLED`.
- Finales: `ORDERS_PICKUP_READY_MESSAGE_ENABLED`,
  `ORDERS_DELIVERY_DISPATCHED_MESSAGE_ENABLED`.
- Mínimo común: `ORDERS_MIN_TOTAL_EUR`; 0 o vacío desactiva el mínimo.

Defaults: modalidades apagadas, revisión y avisos encendidos, mínimo 0. Los
valores efectivos de un servicio pueden ser distintos. Las políticas proceden
solo del entorno; no se trasladan overrides de reservas ni otra cifra manual al
contexto. El asistente recibe el mínimo efectivo y el backend lo exige.

El administrador configura políticas y documentos; la carta y las decisiones
operativas se gestionan en la aplicación del personal. El canal es el existente
`MESSAGE_CHANNEL`, compartido con reservas, con transportes y respaldo configurados.
No se prometen mensajes apagados ni estados no registrados.

## Mensajería y plantillas Twilio

Solicitar las siguientes plantillas de texto, idioma español y categoría Utility.
No se crean plantillas ni se realizan envíos por ejecutar pruebas. Variables:
`{{1}}` nombre, `{{2}}` referencia, `{{3}}` restaurante y solo en aceptación
`{{4}}` importe con moneda. Cada SID se configura en su variable
`TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_<MODALIDAD>_<EVENTO>`.

La auditoría de solo lectura descrita en [WhatsApp](whatsapp-chatbot.md#auditoría-de-plantillas-antes-de-publicar)
contrasta los seis contratos con Twilio antes de publicar o configurar un SID.
No debe omitirse ninguna variable, aunque Twilio tenga un ejemplo de aprobación.
La revisión del 28/10/2026 verificó que las seis plantillas existentes coincidían
con estos textos y posiciones, pero los seis SID estaban sin configurar en los
servicios revisados. Ese estado es una fotografía de la revisión: comprobar
la configuración efectiva antes de activar los avisos. Esta corrección no los configura.

### pedido_recogida_aceptado

Hola {{1}}, hemos aceptado tu pedido para recoger con referencia {{2}} en {{3}} y hemos comenzado a prepararlo. El importe total es de {{4}}. Gracias.

### pedido_recogida_rechazado

Hola {{1}}, no hemos podido aceptar tu solicitud de pedido para recoger con referencia {{2}} en {{3}}. El pedido no se preparará. Sentimos las molestias.

### pedido_recogida_listo

Hola {{1}}, tu pedido con referencia {{2}} en {{3}} ya está preparado y listo para recoger. Puedes pasar a recogerlo en el establecimiento. Gracias.

### pedido_domicilio_aceptado

Hola {{1}}, hemos aceptado tu pedido a domicilio con referencia {{2}} en {{3}} y hemos comenzado a prepararlo. El importe total es de {{4}}. Gracias.

### pedido_domicilio_rechazado

Hola {{1}}, no hemos podido aceptar tu solicitud de pedido a domicilio con referencia {{2}} en {{3}}. El pedido no se preparará. Sentimos las molestias.

### pedido_domicilio_enviado

Hola {{1}}, tu pedido a domicilio con referencia {{2}} en {{3}} ha salido para reparto y está en camino a tu dirección. Gracias.

Las seis variables son:

- `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_RECOGIDA_ACEPTADO`
- `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_RECOGIDA_RECHAZADO`
- `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_RECOGIDA_LISTO`
- `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_DOMICILIO_ACEPTADO`
- `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_DOMICILIO_RECHAZADO`
- `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_DOMICILIO_ENVIADO`

## Outbox y recuperación

Decisiones y finales se guardan con el pedido antes del envío. Se omiten avisos
superados por un estado posterior. `sending` se persiste antes del POST; un timeout
ambiguo o proceso caído pasa a `uncertain`, sin reintento ciego ni respaldo que
pueda duplicarlo. El callback firmado se correlaciona por entrega/intento y no
retrocede estados. Sin SID ni callback, revisar operativamente antes de repetir.
No se garantiza el orden físico de mensajes ya aceptados por el proveedor.

WhatsApp conserva el resumen completo en fragmentos de outbox y solo lo marca
presentado al aceptar todos para envío. El registro confirmado devuelve su
referencia. En aceptación automática por WhatsApp al mismo destinatario se evita
un segundo acuse duplicado. Las respuestas conversacionales a un cliente que
inicia el chat se distinguen de los avisos posteriores de estado.

Sin SID aprobados, se pueden activar modalidades con los **cuatro avisos de estado
apagados**. El chatbot sigue permitiendo preparar y registrar; los eventos siguen
en Avisos. Después de configurar SID también hay que encender los avisos elegidos.
No se crean plantillas ni se envían mensajes por ejecutar tests unitarios.

Cada restaurante necesita POST periódico, cada minuto, a
`/internal/v1/notificaciones/despachar` con su `INTERNAL_DISPATCH_SECRET`.
El despacho inmediato posterior al commit no sustituye esta recuperación.
La conciliación económica diaria es otra tarea y no despacha notificaciones.

## Publicación, activación y comprobación

Las migraciones de pedidos son `e6a9b0c1d2f3` (carta), `f7b0c1d2e3a4` (pedidos),
`a8c1d2e3f4b5` (mensajería) y `b9d2e3f4a5c6` (disponibilidad por producto).
Ver [modelo de datos](modelo-de-datos.md) para head y relaciones. Publicar la
migración global, todos los backends listos y después app/administrador dependientes.
Una publicación web no distribuye otra APK.

Antes de activar: carta revisada, cocina/excepciones, contexto productivo sin
prohibiciones antiguas, mínimo, revisión, transportes, SID si se usarán avisos,
despacho periódico y prueba por ambos canales. El prompt debe dejar presentar
las modalidades habilitadas y decir el total en euros antes de confirmar; el
resumen del backend ya contiene los importes. Las instrucciones no sustituyen
la validación ni garantizan por sí solas lo verbalizado: revisar llamadas reales.

La configuración se aplica por revisión. Desactivar nuevas entradas no borra
histórico; un corte estricto requiere drenar conversaciones de revisiones previas.
No borrar datos ni volver a una imagen incompatible con el head como rollback.
Consultar [alta](alta-nuevo-cliente.md) y [pruebas](pruebas.md).
