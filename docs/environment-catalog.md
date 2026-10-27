# Configuración agrupada de los restaurantes

Revisado el 27 de octubre de 2026. Las fuentes son
`Restaurantes/RestaurantesBackend/alchify/environment-catalog.json` y su copia
`AlchifyAdministrador/src/lib/environment-catalog.json`, con **107 entradas**
actuales. Los tests comprueban cobertura de `Config` e igualdad de ambas copias;
los recuentos de una instalación o revisión anterior no son un catálogo vigente.

## Editor y aplicación

En **Administrador → Configuración**, la pantalla **Variables de entorno de Cloud
Run** permite seleccionar un servicio, actualizar su entorno y editar grupos.
Hay 14 grupos de catálogo y el grupo adicional para claves desconocidas. El grupo
**Pedidos** contiene 15 entradas. Se puede buscar por nombre, etiqueta o descripción.
Los enlaces a una variable seleccionan el tenant y destacan su campo. Los valores
son texto: usar `true`/`false` y punto decimal, por ejemplo `20.50`.

**Guardar y desplegar** valida y sustituye el entorno del contenedor principal,
crea una revisión y sincroniza imagen/entorno de su Job económico. Los cambios no
se aplican por escribir en el campo. Un conflicto requiere actualizar y revisar
el borrador. Los secretos se ocultan en pantalla y no deben copiarse a documentos.
Las variables propias del administrador se configuran en Vercel, no en este editor.

## Pedidos: nueve políticas y seis plantillas

| Variables | Función | Default del código |
|---|---|---|
| `ORDERS_PICKUP_ENABLED`, `ORDERS_DELIVERY_ENABLED` | Nuevas entradas por modalidad | `false` |
| `ORDERS_PICKUP_REQUIRE_CONFIRMATION`, `ORDERS_DELIVERY_REQUIRE_CONFIRMATION` | Aceptación del restaurante antes de preparar | `true` |
| `ORDERS_PICKUP_DECISION_MESSAGE_ENABLED`, `ORDERS_DELIVERY_DECISION_MESSAGE_ENABLED` | Avisos de aceptación manual/automática y rechazo | `true` |
| `ORDERS_PICKUP_READY_MESSAGE_ENABLED`, `ORDERS_DELIVERY_DISPATCHED_MESSAGE_ENABLED` | Avisos de listo/enviado | `true` |
| `ORDERS_MIN_TOTAL_EUR` | Mínimo común, euros; 0 o vacío sin mínimo | `0` |

Las seis `TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_*` identifican aceptación, rechazo y
final de cada modalidad. Empiezan vacías. Necesitan Content SID `HX…` y aprobación
Utility en español. Son independientes de los cuatro interruptores de mensajes;
rellenar los SID no activa avisos apagados. Con WhatsApp como canal, el backend
exige los SID correspondientes a las modalidades y avisos activos. El panel
valida formato y dependencias, no consulta la aprobación del proveedor.

Las políticas de pedidos proceden **solo del entorno**, no de overrides en BD.
Voz y WhatsApp usan el mismo mínimo efectivo. La confirmación del cliente siempre
es necesaria. Para probar sin plantillas, apagar los cuatro avisos de estado;
esto no desactiva las respuestas conversacionales ni los eventos en la app.
[Pedidos](pedidos.md) detalla nombres, variables de las plantillas y estados.

## Reservas y compatibilidad

La duración y el máximo general están en `restaurantes`. Las políticas de solicitudes,
máximo del asistente y antelación admiten columnas configuradas en BD que prevalecen
sobre la herencia de entorno. `ASSISTANT_MAX_PARTY_SIZE` conserva el umbral histórico
inclusive; el límite inclusivo de personas del nuevo ajuste en BD tiene otra
representación. Ver [reservas](reservas.md). No trasladar esa precedencia a pedidos.

`PORT` y `K_*` pertenecen a Cloud Run. `INITIAL_APP_USERNAME/INITIAL_APP_PASSWORD`
son del seed explícito de usuarios, no del Job Alembic. El script histórico
`transfer_reservation_duration.py` es una operación auditada, no una migración ni
un paso que deba repetirse en cada alta.

## Normalización de entorno

El guardado y el workflow completan ajustes productivos conservando valores ya
declarados y claves adicionales. Se retiran `MESSAGE_MODEL`,
`MAX_MENSAJES_HISTORIAL`, `MAX_PARTY_SIZE` y las antiguas `RESERVATION_DURATION_*`.
Un `MESSAGE_MODEL` histórico configurado se traslada a `MESSAGE_CHANNEL` si falta.

Las opciones locales vacías no se materializan en Cloud Run. `TELEFONIA_PORT` se
retira porque el contenedor usa `PORT`. `DATABASE_URL` o una ruta local no vacías
se conservan para evitar pérdida silenciosa. Expo y la cuenta específica de voz
son opciones avanzadas. El normalizador del workflow rechaza referencias a
secretos en vez de aplanarlas; conservarlas por un procedimiento compatible.

`MESSAGE_CHANNEL` y los transportes son compartidos con reservas; no hay canal
independiente exclusivo para pedidos. El catálogo no garantiza que Compose pase
una variable del host al contenedor: comprobar `compose.yaml` o un override local.
