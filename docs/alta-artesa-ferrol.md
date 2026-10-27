# Artesa Ferrol: alta vacía

Alta del **27 de octubre de 2026**, con infraestructura y configuración técnica
copiadas de la revisión lista de Alchi Burger, sin datos operativos ni recursos
de ese restaurante.

## Recursos

| Elemento | Valor |
|---|---|
| Restaurante / tenant | Artesa Ferrol / `artesa-ferrol` |
| Usuario del personal | `artesa-ferrol` |
| Cloud Run | `alchify-artesa-ferrol`, `europe-southwest1` |
| URL | `https://alchify-artesa-ferrol-os6f3lu2qa-no.a.run.app` |
| Bucket | `alchify-artesa-ferrol-assets`, vacío |
| Job económico | `alchify-economics-reconcile-artesa-ferrol` |
| Scheduler económico | `alchify-economics-reconcile-artesa-ferrol-daily`, `europe-west1` |
| Programación económica | `20 3 * * *`, `Europe/Madrid` |
| Dispatcher de notificaciones | `alchify-notificaciones-artesa-ferrol`, cada minuto, **pausado** |
| Estado | Inactivo, pendiente de configuración |
| Suscripción | Ninguna |

La contraseña solicitada se guardó como hash Argon2id y se verificó sin
imprimirla ni guardar el hash en Git. La creación del restaurante y usuario
se auditó en una transacción, con batch
`05d89cf5-80bc-426e-a6bc-2e0cf5167f83`.

Origen: `alchify-alchi-burger-00237-mxb`, imagen del commit
`943e62d63dd948e337e9749cea4959e362436434`. El servicio y el Job nuevos usan
exactamente su digest:

```text
europe-southwest1-docker.pkg.dev/alchify/alchify/alchify-backend@sha256:13565ae64ec6f262ce1a68c6231e5402d2d8b05be92c0b7b3f85f6f918a5bc78
```

Se conserva la configuración de cómputo del origen: 1 CPU, 512 MiB,
concurrencia 80, timeout 300 s y escalado 0–20. La cuenta runtime es
`alchify-runtime@alchify.iam.gserviceaccount.com`; runtime y administrador
tienen `roles/storage.objectUser` sobre el bucket propio. El acceso al servicio
es público, con la autenticación de aplicación habitual.

## Configuración inicial

Las 103 variables técnicas incluyen las nueve políticas `ORDERS_*` y los seis
SID de pedidos. Se conservaron credenciales compartidas, conexión SQL, modelos,
voz y parámetros técnicos. Se personalizaron tenant, nombre, bucket y host.

No se heredaron contacto, nombre del asistente, números/remitentes, destinos de
transferencia, caller ID ni plantillas Twilio. Canales y transferencia apagados:
`MESSAGE_CHANNEL=none`, `SMS_ENABLED=false`, `WHATSAPP_ENABLED=false`,
`WHATSAPP_CHATBOT_ENABLED=false`, `CALL_TRANSFER_ENABLED=false`.

`ALCHIFY_MODE=complete`, `SALUDO_GRABACION=true` y modo asturiano apagado.
Los límites particulares del asistente y antelación están en 0; no se copió
el mínimo de pedidos de 20 euros ni las modalidades activadas de la demo.
Recogida/domicilio quedan apagados, mínimo 0 y revisión/avisos en sus defaults
del catálogo. Los seis SID de pedidos están vacíos.

PostgreSQL comienza con duración 60 minutos, máximo general 40, `Europe/Madrid`,
`es-ES` y numeración global, pendientes de confirmar. Asistente, contacto,
mensajes, horarios, excepciones, zonas, mesas, recursos y carta quedan vacíos.
No se copian reservas, pedidos, llamadas, sesiones, avisos ni consumo.
La base compartida ya estaba en `b9d2e3f4a5c6`; no se ejecutó una migración.

La revisión lleva `alchify.co/onboarding=pending`. El workflow omite este
servicio en `active` y `all` mientras conserve ese marcador. Al retirarlo,
también se incluye en los despliegues automáticos. Su destino individual exige
haber completado y activado la configuración. El administrador retira el
marcador al solicitar la revisión activa y mantiene las comprobaciones de salud.

## Completar desde el administrador

Abrir [Artesa Ferrol → Configuración](https://admin.alchify.co/restaurantes/artesa-ferrol?tab=configuracion).

1. Completar nombre del asistente, correo, textos, duración/máximo y políticas.
2. Añadir ubicaciones, cocina/apertura y excepciones; configurar inventario y
   planos cuando se conozcan. El inventario de mesas puede estar vacío.
3. Registrar exactamente un prompt principal activo. La plantilla vigente
   `scripts/system_prompt.example.md` permite las herramientas de pedidos;
   añadir instrucciones/documentos propios cuando estén disponibles.
4. Configurar canales, números y plantillas en
   [Variables de Cloud Run](https://admin.alchify.co/configuracion?restaurant=artesa-ferrol).
   No reutilizar webhooks o remitentes de otro restaurante. El saludo dinámico
   no exige WAV; el grabado sí.
5. Marcar activo y usar **Guardar y desplegar**. Sin ubicación, cocina y prompt
   no se obtiene readiness ni acceso del personal.
6. Para pedidos, cargar productos en la app/API y habilitar ambos indicadores
   de cada producto admitido; elegir modalidades, mínimo y revisión en entorno.
   Antes de usar avisos, configurar SID o apagar los cuatro avisos de estado.
7. Reanudar en Google Cloud el Scheduler
   `alchify-notificaciones-artesa-ferrol` después de completar el alta y los
   canales. Está preparado con URL y secreto interno del servicio; no se ha
   ejecutado para enviar mensajes. La conciliación económica diaria es otra tarea.

El usuario figura en el enrutamiento incorporado de la app y en la lista pública
completa de producción de Vercel. La contraseña solo está en la BD como hash.
La web necesita publicar la compilación nueva; las APK ya instaladas no cambian
por una publicación web. No se ha solicitado una compilación EAS en esta alta.

## Verificación de infraestructura

- Servicio y Job con el mismo digest y las mismas 103 variables.
- Bucket vacío, con permisos propios para runtime y administrador.
- `/health/live`: 200. `/health/ready`: 503 esperado mientras esté inactivo.
- Las rutas de personal devuelven 503 mientras el servicio esté pendiente;
  no se presenta este estado como un login operativo.
- Scheduler económico creado; dispatcher preparado y pausado.
- No se han conectado números ni alterado webhooks, realizado llamadas,
  enviado mensajes o invocado Gemini. No se ha ejecutado el Job como prueba.
- La plantilla de configuración de Alchi Burger se comparó antes/después y
  permanece sin cambios.

## Comprobaciones de la publicación

- Backend: suite completa con PostgreSQL 16 desechable local, migrado desde
  cero hasta el head: **1031 passed, 6 skipped**. Comando:
  `python -m pytest -q -x -o faulthandler_timeout=60`, con `TEST_DATABASE_URL`
  y `DATABASE_URL` apuntando exclusivamente a `alchify_artesa_test` local y
  `RUN_EXTERNAL_TESTS=0`. El contenedor se eliminó al terminar. Dos intentos
  anteriores sin una base de pruebas operativa se interrumpieron y no se
  consideran verificaciones válidas.
- Contrato de workflow/catálogo: **20 passed** en la ejecución enfocada.
- Administrador: lint, typecheck, **121 tests** y build correctos.
- App: lint, typecheck, **104 tests** y export web correctos.
- Configuración pública de Vercel: cinco entradas, incluida Artesa Ferrol,
  preservando las cuatro existentes. No contiene contraseñas.
- Listado del administrador: consulta SQL confirmada con el restaurante nuevo;
  resolución del servicio por su `RESTAURANT_ID` contrastada con Cloud Run.
  No se ha usado una sesión web autenticada del administrador.
- Cloud Logging confirma que el motivo del readiness pendiente es
  `Restaurante inactivo: artesa-ferrol`.

Esta publicación cambia referencias de infraestructura, pruebas y clientes,
sin cambiar el runtime del backend. El workflow ejecuta sus tests y omite la
reconstrucción, migración y redespliegue de los backends existentes. La creación
inicial ha reutilizado la imagen publicada del origen; futuras publicaciones
operan mediante el workflow habitual. App y administrador se publican con
la integración Git de Vercel; comprobar sus deployments asociados al commit
de esta alta antes de considerar terminada la publicación.

Guía general: [alta-nuevo-cliente.md](alta-nuevo-cliente.md).
