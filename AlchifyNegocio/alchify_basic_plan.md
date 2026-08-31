# Plan de implementación — Alchify Basic

## Objetivo

Incorporar `ALCHIFY_MODE` con los modos `complete`, `basic` e `integrated`. El valor predeterminado será `complete`; `basic` gestionará solicitudes manuales sin consultar disponibilidad ni asignar mesas; `integrated` quedará reservado y provocará un error explícito de arranque hasta que se implemente.

La mensajería al cliente continuará dependiendo exclusivamente de `MESSAGE_CHANNEL` (`sms`, `whatsapp` o `none`), igual que en el modo completo.

## Comportamiento de `basic`

- Todos los canales conversacionales recopilan los datos y crean una solicitud `pendiente`.
- La solicitud no consulta disponibilidad, no asigna mesas y no bloquea capacidad.
- La aplicación avisa al encargado mediante su bandeja y las notificaciones push existentes.
- El encargado puede corregir los datos y después aceptar o rechazar.
- Aceptar convierte la solicitud en `confirmada`, genera su código y programa el comprobante mediante el canal configurado.
- Rechazar la convierte en `cancelada` y programa el aviso correspondiente mediante el mismo servicio de mensajería.
- Con `MESSAGE_CHANNEL=none` no se programa ni se anuncia ningún envío.
- Los fallos del proveedor no revierten la decisión y permanecen en la cola de reintentos.

## Backend y persistencia

- Añadir el modo a la configuración, Docker Compose, ejemplos de entorno y despliegues de Cloud Run.
- Ampliar el modelo de reservas con estado `pendiente`, asignación `externa`, modo de servicio y metadatos de decisión.
- Permitir que una solicitud pendiente no tenga código de confirmación.
- Crear endpoints autenticados para listar, consultar, editar, aceptar y rechazar solicitudes.
- Bloquear en `basic` las operaciones de mesas, disponibilidad y gestión completa de reservas.
- Exponer el modo y sus capacidades en las respuestas de autenticación.
- Mantener intacto el comportamiento de `complete`.

## Aplicación

- En `basic`, redirigir a una interfaz de `Solicitudes` con pestañas `Pendientes` e `Historial` y conservar `Cuenta`.
- Ocultar agenda, mesas, configuración, disponibilidad, altas manuales y el centro general de avisos.
- Permitir editar una pendiente y mostrar acciones explícitas para aceptar o rechazar.
- Advertir antes de aceptar que Alchify no ha comprobado disponibilidad.
- Abrir el detalle de la solicitud al pulsar una notificación push.
- Mantener la interfaz actual sin cambios cuando el backend indique `complete`.

## Verificación

- Probar configuración válida, valor predeterminado, valores desconocidos y bloqueo de `integrated`.
- Ejecutar la regresión completa en modo `complete`.
- Probar creación desde voz, texto y WhatsApp sin asignaciones ni consultas de disponibilidad.
- Probar edición, aceptación, rechazo, concurrencia y solicitudes con hora pasada.
- Probar `MESSAGE_CHANNEL=sms`, `whatsapp` y `none`, incluyendo reintentos y deduplicación.
- Probar la protección de API y rutas de aplicación, push, estados vacíos y errores de red.

