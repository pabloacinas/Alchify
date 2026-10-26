# Pedidos de restaurantes

## Iteraciones

1. Carta estructurada y configuración por entorno.
2. Núcleo transaccional, estados, referencia y API.
3. Avisos con estado vigente y aplicación operativa.
4. Mensajería, plantillas, reintentos y entrega conversacional.
5. Herramientas de voz Live.
6. Chatbot de WhatsApp y comprobación del recorrido completo.

La carta de pedidos se mantiene desde Ajustes de la aplicación. El menú del
día y los documentos siguen siendo contexto: no autorizan productos ni precios.
Una variante con precio distinto se registra como otro producto. No hay stock,
pagos online ni suplemento de reparto. Las notas por línea no cambian el precio.

Las políticas `ORDERS_*` proceden solo del entorno. `ORDERS_MIN_TOTAL_EUR`
es la única fuente del mínimo; los documentos como `pedidos.md` no deben
contener una segunda cifra mantenida manualmente. Se entrega desactivado.

Cada cambio de esquema añade una revisión Alembic y actualiza
`EXPECTED_SCHEMA_REVISION`. Publicar la migración global y todos los backends
antes de activar las modalidades y distribuir los clientes actualizados.

## Mensajería y plantillas Twilio

Solicitar las siguientes plantillas de texto, idioma español y categoría Utility.
No se crean plantillas ni se realizan envíos por ejecutar pruebas. Variables:
`{{1}}` nombre, `{{2}}` referencia, `{{3}}` restaurante y solo en aceptación
`{{4}}` importe con moneda. Cada SID se configura en su variable
`TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_<MODALIDAD>_<EVENTO>`.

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


Las decisiones y finales se guardan con el pedido antes del envío. Se omiten los
avisos pendientes superados por un estado posterior. `sending` se persiste antes
del POST; un timeout ambiguo o un proceso caído pasa a `uncertain`, nunca a un
reintento ciego ni a fallback. El callback firmado, correlacionado por entrega e
intento, permite recuperar el resultado e ignora estados atrasados. Un resultado
sin callback ni SID requiere comprobación operativa antes de repetir un envío.
El orden físico de mensajes ya aceptados por Twilio no se puede garantizar.

El endpoint existente `POST /internal/v1/notificaciones/despachar` debe invocarse
cada minuto por restaurante con `INTERNAL_DISPATCH_SECRET`. El despacho inmediato
posterior al commit no sustituye esa recuperación periódica. Los resúmenes de
WhatsApp no se truncan: la outbox conserva cada fragmento, y la propuesta solo
queda presentada cuando se han aceptado todos los fragmentos para envío.
