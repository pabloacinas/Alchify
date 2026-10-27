# Arquitectura y estructura del repositorio

Referencia del código versionado, revisada el 27 de octubre de 2026.

## Paquetes presentes

| Ruta | Función | Ejecución/publicación |
|---|---|---|
| `Restaurantes/RestaurantesBackend/` | FastAPI: reservas, pedidos, autenticación, voz Live, WhatsApp, avisos y economía | Python 3.11; un servicio Cloud Run y bucket por restaurante, imagen común y PostgreSQL compartido |
| `Restaurantes/RestaurantesRealtimeTest/` | Simulador de voz y WhatsApp | Python local y PostgreSQL desechable; sesiones reales de Gemini solo por ejecución explícita |
| `AlchifyAplicacion/Web/` | Cliente del personal: agenda, mesas, pedidos, carta, avisos y cuenta | Expo 57/React Native; web estática en Vercel y perfiles EAS para Android |
| `AlchifyAdministrador/` | Configuración, recursos, Cloud Run, suscripciones, pagos y auditoría | Next.js; SQL/Google Cloud solo desde servidor; Vercel |
| `AlchifyWeb/` | Web comercial, demostraciones y descarga Android | Next.js en Vercel; demos locales independientes de datos operativos |
| `Clinicas/ClinicasBackend/` | Citas de agenda única y canales propios de clínicas | Paquete `alchify_clinics`, base lógica y Alembic independientes; workflow manual |
| `docs/` | Guías comunes | Índice en [README.md](README.md) |

Los componentes MCP, Video Studio y Negocio citados en documentos anteriores no
están incluidos como paquetes versionados en este checkout. `src/` en la raíz
contiene activos auxiliares; los frontends productivos tienen manifiestos propios
en sus carpetas. La presencia de un plan o workflow antiguo no acredita un servicio desplegado.

## Backend de restaurantes

La entrada es `alchify.telephony.server:app`. Integra `/health/live`,
`/health/ready`, la API autenticada `/api/v1`, webhooks Twilio, `/media` y endpoints
internos protegidos por `INTERNAL_DISPATCH_SECRET`.

- `alchify/restaurant/`: carga del restaurante, horarios, excepciones y recursos.
- `alchify/reservations/` y `alchify/database/repository.py`: reglas de reserva,
  disponibilidad y asignación concurrente de mesas.
- `alchify/pedidos/`: carta, validación, cotización, registro y estados del pedido;
  adaptador conversacional y mensajería. No asigna mesas ni utiliza aforo.
- `alchify/voice/live/`: orquestación Gemini Live y control de turnos de voz.
- `alchify/whatsapp_chatbot/`: agente conversacional, sesiones PostgreSQL y webhook.
- `alchify/notifications/` y `alchify/messaging/`: eventos, outbox, transportes y reintentos.
- `alchify/auth/`, `billing/`, `economics/` y `telephony/`: acceso, consumo,
  costes e historial. El administrador es el propietario de operaciones Stripe.
- `alembic/`: única autoridad del esquema; `scripts/`: bootstrap y operaciones explícitas.

Voz y WhatsApp conservan mecanismos conversacionales distintos. Comparten reglas
de negocio y persistencia, pero no comparten un único bucle ni un borrador de reserva
y pedido. Ambos presentan resumen y requieren aceptación antes del registro.
Las herramientas de pedidos no se declaran cuando ambas modalidades están apagadas.

## Identidad y fuentes de verdad

El tenant procede de `RESTAURANT_ID` en la revisión de Cloud Run y se contrasta
con el JWT. No se elige mediante un parámetro público. Filtros explícitos, guardas
ORM y claves compuestas separan datos; PostgreSQL no usa RLS en restaurantes.

| Información | Fuente |
|---|---|
| Nombre, calendario, duración, ubicaciones y mesas | PostgreSQL del restaurante |
| Políticas de solicitudes y límites de reservas | Columnas de `restaurantes` cuando están configuradas; entorno como herencia compatible |
| Activación, revisión, avisos y mínimo de pedidos | Solo entorno `ORDERS_*`; sin precedencia de BD |
| Productos y precios autorizados para pedidos | `productos_pedido`; activo y `disponible_para_pedidos` |
| Histórico de una comanda | `pedido_lineas`, con nombres y precios conservados |
| Prompt, instrucciones y contexto documental | Objetos GCS registrados en `restaurant_resources`, con checksum |
| Infraestructura y canales | Variables de la revisión Cloud Run; catálogo común backend/administrador |

Los documentos no crean productos ni sustituyen precios o mínimos. El bootstrap
no importa la carta. Los cambios de documentos refrescan conversaciones nuevas;
prompt, instrucciones, audios y entorno se aplican mediante una nueva revisión.

## Consumidores y despliegue

El personal inicia sesión contra el backend asociado a su usuario mediante
`src/config/restaurants.ts` o `EXPO_PUBLIC_RESTAURANTS_JSON`. El administrador
opera directamente la misma BD desde servidor y configura cada servicio por tenant.
No dispone de la bandeja operativa de pedidos ni de un editor de productos.

La publicación normal es [GitHub Actions y Vercel Git](build.md): migración global,
backends listos y luego clientes dependientes. Para ese orden estricto pueden
necesitarse publicaciones separadas: Vercel no espera automáticamente al workflow.
Cada restaurante necesita despacho periódico de notificaciones; la conciliación
económica diaria es otra tarea distinta.

Clínicas no importa `alchify`, no comparte la base lógica de restaurantes y no
hereda la carta ni los pedidos. La app y el administrador actuales siguen dirigidos
a restaurantes. Ver [modelo de datos](modelo-de-datos.md) y [pruebas](pruebas.md).
