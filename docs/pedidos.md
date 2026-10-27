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

## Conversación y aceptación

Voz usa herramientas Live de carta, preparación, confirmación y abandono.
WhatsApp usa el agente productivo con su sesión PostgreSQL. Sus borradores se
separan de reservas; un cambio de intención invalida la propuesta anterior.
Correcciones requieren otro resumen y otro turno. Solo se registra tras un
resultado exitoso; los pedidos registrados no se editan ni cancelan en esta versión.
El teléfono alternativo es contacto, nunca identidad de la sesión.

La revisión manual es independiente por modalidad. Con revisión nace pendiente;
sin ella, en preparación. Los finales operativos son enviado o listo para recoger,
y desde pendiente se puede rechazar. El horario limita nuevas altas, pero no la
gestión posterior. Desactivar una modalidad no oculta ni bloquea su histórico.

## Publicación y activación

Aplicar Alembic mediante el Job global y publicar todos los backends con
`EXPECTED_SCHEMA_REVISION=b9d2e3f4a5c6`. Después verificar aplicación y administrador,
y distribuir la compilación nativa cuando corresponda. La activación exige carta
revisada, SID aprobados cuando se use WhatsApp proactivo y despacho periódico
comprobado. Las variables se aplican por revisión: un corte estricto de admisión
requiere drenar conversaciones atendidas por revisiones anteriores. Para desactivar
solo las altas, apagar las modalidades conservando la imagen y el esquema.
No volver a una imagen de head anterior ni borrar datos históricos como rollback.


## Carta y disponibilidad para pedidos

La carta puede incluir productos que no se sirven para recogida ni domicilio.
`activo` indica que el producto sigue vigente; `disponible_para_pedidos` permite
incluirlo en pedidos únicamente si también está activo. En Ajustes → Carta se
editan ambos indicadores por separado. Los productos nuevos tienen el segundo
desmarcado; la migración `b9d2e3f4a5c6` habilita los existentes para conservar su
comportamiento. Editar desde un cliente anterior que omite el campo conserva
su valor. El asistente solo consulta productos habilitados y el backend vuelve
a comprobarlos al registrar. Desmarcar un producto no cambia pedidos históricos.
Publicar la migración global antes del backend y después la aplicación.
