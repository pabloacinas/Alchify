-- Vacía los datos operativos de prueba sin borrar usuarios, mesas,
-- ubicaciones ni suscripciones/configuración de notificaciones.
--
-- Ejecutar únicamente contra la base de datos de desarrollo. En PowerShell,
-- desde RestaurantesBackend:
--   Get-Content .\scripts\limpiar_datos_operativos.sql -Raw |
--     docker compose exec -T postgres psql -U alchify -d alchify
--
-- La operación es irreversible y reinicia los identificadores de estas tablas.
BEGIN;

TRUNCATE TABLE
    message_deliveries,
    whatsapp_chat_sessions,
    pedido_lineas,
    pedidos,
    push_deliveries,
    notification_reads,
    notification_events,
    llamadas,
    reservas_mesas,
    reservas
RESTART IDENTITY;

COMMIT;
