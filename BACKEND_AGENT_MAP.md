# Mapa rápido para agentes: AlchifyBackend

El grafo de `graphify-out/` contiene 2.054 nodos y 5.620 relaciones del backend. Úsalo como índice previo a cualquier implementación para reducir lectura de código irrelevante.

## Cómo localizar una funcionalidad

Desde la raíz del repositorio:

```powershell
graphify query "¿Qué módulos implementan <funcionalidad> y qué pruebas la cubren?"
```

Después, abre las rutas y símbolos devueltos por el grafo. Contrasta las relaciones marcadas como `INFERRED` con el código antes de tomar decisiones de diseño.

## Rutas iniciales por dominio

| Si la petición trata de… | Empieza consultando… |
| --- | --- |
| Reservas, mesas, disponibilidad | `GestorReservas`, `ManagementService`, `PostgresRepository`, `alchify/reservations/` |
| API administrativa, autenticación | `alchify/api/`, `alchify/auth/`, `get_user_context` |
| Llamadas y streaming de voz | `ControladorTelefoniaLive`, `LiveTurnOrchestrator`, `GeminiLiveSession`, `alchify/telephony/`, `alchify/voice/live/` |
| WhatsApp y mensajería | `WhatsAppChatbotService`, `alchify/whatsapp_chatbot/`, `alchify/messaging/` |
| Costes, planes o facturación | `CallEconomics`, `EconomicsService`, `alchify/billing/`, `alchify/economics/` |
| Restaurante activo, configuración o prompts | `Config`, `get_restaurant_config`, `alchify/restaurant/`, `alchify/config.py` |
| Persistencia, migraciones o transacciones | `PostgresRepository`, `get_db_session`, `alchify/database/`, `alembic/` |
| Notificaciones | `alchify/notifications/`, `alchify/messaging/`, rutas API de notificaciones |

## Límites importantes

- `Config` es el mayor punto de conexión (200 relaciones): cambios aquí son transversales.
- Los flujos de reservas cruzan canales de voz y WhatsApp, repositorio PostgreSQL y pruebas de orquestación.
- El cierre de llamadas no debe bloquearse por la conciliación de costes; esta se diseña como trabajo asíncrono.
- El backend es multi-restaurante: la identidad del tenant viene de `RESTAURANT_ID`; no asumas configuración global mutable.

## Mantener el mapa vigente

Tras cambios sustanciales en `AlchifyBackend/`, actualiza el grafo de forma incremental con Graphify. Conserva `graphify-out/manifest.json`, porque evita reanalizar los archivos que no cambiaron.
