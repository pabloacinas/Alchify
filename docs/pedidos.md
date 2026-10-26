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
