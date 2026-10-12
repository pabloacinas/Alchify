# Piloto Terra Astur Avilés — confirmación manual

Este piloto utiliza `ALCHIFY_MODE=complete` con
`RESERVATIONS_REQUIRE_CONFIRMATION=true`: las reservas de IA llegan como
solicitudes pendientes, sin consultar ni bloquear mesas. El encargado conserva
la aplicación completa y acepta o rechaza desde Avisos. La aceptación necesita
ubicaciones y mesas configuradas, porque comprueba y asigna capacidad.

## Configuración del servicio

Cuando se autorice el despliegue, configurar en el servicio del restaurante:

```text
ALCHIFY_MODE=complete
RESERVATIONS_REQUIRE_CONFIRMATION=true
```

Conservar `MESSAGE_CHANNEL` según el canal contratado (`sms`, `whatsapp` o
`none`). Al enviar la solicitud, la IA comunica que está pendiente; el
comprobante se envía después de aceptar y asignar mesas.

Aplicar primero la revisión Alembic `e0a3b4c5d6f7` mediante el Job de
migraciones, después publicar el backend y el administrador por los mecanismos
descritos en `build.md`. Este documento no ejecuta ninguna operación.

## Activar la confirmación automática

Mantener `ALCHIFY_MODE=complete` y cambiar
`RESERVATIONS_REQUIRE_CONFIRMATION=false`. Las nuevas reservas de IA se
confirman y asignan mesas si hay disponibilidad. Las solicitudes existentes
continúan pendientes en Avisos y se resuelven individualmente; el cambio
de variable no las acepta ni las oculta.
