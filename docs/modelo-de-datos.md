# Modelo de datos

Referencia revisada el **27 de octubre de 2026** contra modelos y migraciones.
Alembic prevalece: algunas tablas administrativas se crean en migraciones y no
tienen una clase ORM en el backend. No crear ni alterar tablas desde aplicaciones.

## Autoridades y versiones

| Sector | Migraciones | Head a esta fecha |
|---|---|---|
| Restaurantes | `Restaurantes/RestaurantesBackend/alembic/` | `b9d2e3f4a5c6` |
| Clínicas | `Clinicas/ClinicasBackend/alembic/` | `clinic_0001` |

Cada `Config.EXPECTED_SCHEMA_REVISION` debe coincidir con su head. Comprobarlo
con `python -m alembic heads` desde el componente; no reutilizar una revisión
histórica al publicar. Las bases lógicas de ambos sectores son distintas.

## Restaurantes: entidades

| Grupo | Tablas y responsabilidad |
|---|---|
| Restaurante | `restaurantes`: identidad, estado, zona, idioma, mensajes, duración, máximos y políticas propias de reservas |
| Calendario | `restaurant_schedule_periods`, `restaurant_schedule_exceptions`: apertura y cocina, tramos semanales y excepciones por fecha |
| Recursos | `restaurant_resources`: tipo, ruta del objeto, orden, activación, obligatoriedad y SHA-256; el contenido vive en GCS/local |
| Sala | `ubicaciones`, `mesas`: inventario, capacidad, numeración y geometría de planos/fondos/sillas |
| Reservas | `reservas`, `reservas_mesas`: datos del cliente, estado, observaciones, código e intervalos asignados a mesas |
| Compatibilidad externa | `external_reservation_references`, `reservation_provider_operations`: referencias y recuperación del modo integrado obsoleto |
| Carta y pedidos | `productos_pedido`, `pedidos`, `pedido_lineas`: catálogo y histórico de ventas solicitadas |
| Personal | `app_users`, `refresh_sessions`: cuentas de restaurante, contraseñas hash y renovación de sesión |
| Administrador | `admin_users`, `admin_audit_log`: acceso privado y auditoría append-only antes/después, con `batch_id` |
| Avisos | `notification_events`, `notification_reads`: eventos históricos y lectura compartida |
| Mensajes | `message_deliveries`, `whatsapp_chat_sessions`: outbox y conversación persistente |
| Push | `push_settings`, `push_subscriptions`, `push_deliveries`: preferencias, dispositivos y cola |
| Llamadas | `llamadas`: historial, log y relaciones con gestiones; no se almacena audio |
| Costes | `call_economics`, `call_cost_components`, `call_ai_usage_events`, `pricing_catalog`, `fx_rates`: estimaciones, precios fechados y conciliación |
| Comercial | `billing_plans`, `billing_plan_components`, `billing_subscriptions`, `billing_subscription_restaurants`, `billing_usage_events`: planes, membresías históricas y consumo |
| Cobros del servicio Alchify | `billing_payment_operations`, `billing_cycles`, `billing_invoices`, `billing_stripe_events`: operaciones Stripe y ciclos/facturas conservados |

Las tablas antiguas `llamadas_mensajes` y `llamadas_reordenada` aparecen en la
historia de Alembic; no son entidades actuales. `alembic_version` registra el esquema.

## Carta y pedidos

`productos_pedido` guarda `restaurant_id`, nombre, descripción, aliases, precio
entero en céntimos, `activo`, `disponible_para_pedidos` y versión. Un producto
nuevo tiene `activo=true` y `disponible_para_pedidos=false`. La migración del
segundo indicador habilita las filas anteriores para conservar su comportamiento.
La búsqueda para pedidos exige ambos indicadores; la gestión puede consultar toda la carta.
Botella/copa o variantes con distinto precio son productos separados.

`pedidos` guarda referencia única por restaurante, modalidad `recogida|domicilio`,
cliente, teléfono, dirección JSONB solo para domicilio, pago `efectivo|tarjeta`,
total en céntimos, revisión manual aplicada, estado, versión y fechas. Conserva
origen `voz|whatsapp`, llamada de origen opcional y usuario de decisión.
`operation_key` y `command_hash` identifican reintentos de la misma confirmación.

`pedido_lineas` usa `(restaurant_id,pedido_id,posicion)` como clave. Conserva ID
del producto, nombre, cantidad, precio unitario, importe y notas acordados. No
consulta el precio actual para reconstruir el histórico. No hay stock, suplemento
de reparto ni cobro online. Las notas no alteran el precio.

Estados permitidos:

- Recogida: `pendiente → en_preparacion → listo_para_recoger`.
- Domicilio: `pendiente → en_preparacion → enviado`.
- Desde pendiente se permite `rechazado`; sin revisión se omite pendiente.

No existen `recogido` ni `entregado`. El registro verifica carta, mínimo y horario
de cocina y bloquea productos antes de recalcular la propuesta. Las decisiones
bloquean el pedido y comprueban versión. Pedido, líneas, evento y outbox se
confirman juntos. Desactivar modalidades o productos no borra el histórico ni
impide gestionar pedidos ya registrados.

El mínimo y las políticas de pedidos no se duplican en `restaurantes`: son
variables de entorno. Esto difiere de las políticas heredables de reservas.

## Relaciones, eventos y fiabilidad

Las filas operativas incluyen `restaurant_id`; las relaciones compuestas evitan
cruzar pedidos, productos, llamadas, personal y reservas de distintos restaurantes.
En mesas, `pk` es la identidad interna y `id` el número visible. Las exclusiones
PostgreSQL protegen intervalos de ocupación de mesas; los pedidos no las utilizan.

`notification_events` puede referenciar una reserva o un pedido, nunca ambos.
Su snapshot es histórico; los botones de Avisos se calculan con la entidad vigente
y solo se ofrecen en la última fila correspondiente. Leído no equivale a aceptado.

`message_deliveries` permite entrega ligada a evento o sesión de chat, deduplicación
por tenant, estado de proveedor e intentos. Además de `pending/retry/sent/dead`,
pedidos utiliza `sending/uncertain/superseded`. Un timeout ambiguo no causa un
reenvío ciego; los callbacks firmados permiten reconciliar sin retroceder estado.
Un resultado sin SID ni callback requiere revisión operativa. Ver [Pedidos](pedidos.md).

## Clínicas

Su modelo usa `clinicas`, `clinic_schedule_periods`, `clinic_schedule_exceptions`,
`clinic_resources`, `citas` y `appointment_operations`, con `clinic_id` y una
agenda por clínica. Conserva infraestructura propia de usuarios, sesiones,
mensajes, avisos, auditoría, consumo y costes. No hay mesas, comensales ni pedidos.
Las tablas comerciales copiadas no convierten al backend en propietario de Stripe.
Ver [arquitectura de clínicas](../Clinicas/ClinicasBackend/docs/architecture.md).
