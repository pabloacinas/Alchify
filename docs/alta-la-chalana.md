# La Chalana: alta vacía y pasos para activarla

> **Registro histórico del alta del 12/10/2026.** Los valores vacíos, readiness 503,
> número de variables, imagen y tareas pendientes describen esa intervención,
> no el estado actual del servicio. La Chalana ha participado después en el
> despliegue verificado de pedidos; consultar administrador y Cloud Run para su
> configuración efectiva. Para altas nuevas usar [alta-nuevo-cliente.md](alta-nuevo-cliente.md)
> y para esquema actual [modelo-de-datos.md](modelo-de-datos.md).

Alta creada el **12 de octubre de 2026**, según las respuestas del usuario:
configuración técnica copiada de Alchi Burger, datos del restaurante vacíos,
usuario propio y sin suscripción. No se copiaron documentos, audios, horarios,
zonas, mesas, planos ni datos operativos de otro restaurante.

## Recursos creados

| Elemento | Valor |
| --- | --- |
| Nombre / tenant | La Chalana / `la-chalana` |
| Usuario de personal | `chalana` |
| Cloud Run | `alchify-la-chalana`, `europe-southwest1` |
| URL | `https://alchify-la-chalana-os6f3lu2qa-no.a.run.app` |
| Bucket vacío | `alchify-la-chalana-assets` |
| Job económico | `alchify-economics-reconcile-la-chalana` |
| Scheduler | `alchify-economics-reconcile-la-chalana-daily`, `europe-west1` |
| Programación | `15 3 * * *`, `Europe/Madrid` |
| Suscripción | Ninguna |
| Estado inicial | Inactivo y pendiente de configuración |

La contraseña solicitada se guardó como hash Argon2id; no se documenta en Git.
El alta del tenant y usuario se registró en `admin_audit_log` en una transacción.
El esquema compartido coincide con `c8e1f2a3b4d5`; no se ejecutaron migraciones.

La imagen es exactamente el digest de la revisión lista de Alchi Burger
`alchify-alchi-burger-00210-4lb`:

```text
europe-southwest1-docker.pkg.dev/alchify/alchify/alchify-backend@sha256:35641955a0e79e10561272382e1c7b8ef4dbd2a251f1506e7feeea39b4f37638
```

Se mantienen 89 variables declaradas, credenciales compartidas y modelos del
origen; CPU 1, memoria 512 MiB, concurrencia 80, timeout 300 s y escalado 0–20.
El Job usa la misma imagen y entorno que La Chalana, cuenta `alchify-migrate`,
Cloud SQL y comando `python scripts/reconcile_call_economics.py --limit 200`.
La cuenta runtime y la del administrador tienen `roles/storage.objectUser`
sobre el bucket nuevo. El servicio tiene acceso público como el origen.

Para respetar el alta vacía se eliminaron los valores de nombres/contacto del
asistente, números de SMS/WhatsApp/transferencia, caller ID y Content SID.
Los canales y transferencia quedan desactivados (`MESSAGE_CHANNEL=none`,
`SMS_ENABLED=false`, `WHATSAPP_ENABLED=false`, `WHATSAPP_CHATBOT_ENABLED=false`,
`CALL_TRANSFER_ENABLED=false`). El personaje asturiano queda desactivado y las
restricciones de grupo/antelación del asistente sin activar. El nombre del
restaurante, identidad, bucket y host público corresponden a La Chalana.
Los webhooks y la configuración de Alchi Burger no se modificaron.

## Qué completar desde el administrador

Abre [La Chalana → Configuración](https://admin.alchify.co/restaurantes/la-chalana?tab=configuracion).

1. **Datos generales:** nombre del asistente, correo de contacto, duración de
   reserva y máximo de comensales. Revisa idioma, zona horaria y numeración.
   La base exige valores positivos para duración y máximo: inicialmente están
   sus defaults de **60 minutos y 40 personas**, no valores copiados del origen.
   `Europe/Madrid` y `es-ES` son los defaults técnicos del esquema.
2. **Horarios:** añade los tramos de apertura y cocina y las excepciones por
   fecha. Para activar el modo completo hace falta al menos un tramo de cocina.
3. **Ubicaciones y mesas:** crea las zonas y su inventario real. Hace falta al
   menos una ubicación; el inventario de mesas puede estar vacío, aunque sin
   mesas no habrá disponibilidad de reservas locales. Los planos y fondos se
   pueden preparar posteriormente desde la aplicación de personal.
4. **Recursos:** añade exactamente un **Prompt del sistema** activo, por ejemplo
   `prompts/system.md`. Puedes partir de
   [`system_prompt.example.md`](../Restaurantes/RestaurantesBackend/scripts/system_prompt.example.md),
   que usa placeholders admitidos y no contiene contexto de Alchi Burger.
   Añade instrucciones propias y documentos de carta/horarios cuando los tengas.
   El panel calcula checksum y tipo al guardar; no los introduzcas manualmente.
5. **Saludos y plantillas:** completa los textos y los resguardos que quieras
   usar. El saludo inicial y la despedida telefónica guardados en PostgreSQL no
   gobiernan el flujo de voz actual. Para voz, configura el prompt y el modo de
   saludo técnico según el siguiente apartado.
6. Marca el restaurante **activo** y pulsa **Guardar y desplegar** cuando los
   datos y recursos obligatorios estén completos. La confirmación exige una
   revisión lista, tráfico dirigido a ella y `/health/ready` correcto.

Puedes dejarlo inactivo mientras preparas el alta. Para guardar borradores,
el formulario exige nombre de asistente, email válido, idioma/zona válidos y
los valores numéricos, incluso aunque el restaurante siga inactivo.

En [Configuración → Infraestructura](https://admin.alchify.co/configuracion?restaurant=la-chalana),
selecciona el servicio de La Chalana y completa cuando corresponda:

- Números/remitentes de voz, SMS, WhatsApp y destino de transferencia; Content
  SID de las plantillas aprobadas que vayas a utilizar. Comprueba también caller
  ID, región/cuenta de voz y credenciales aplicables.
- `MESSAGE_CHANNEL`, `SMS_ENABLED`, `WHATSAPP_ENABLED`,
  `WHATSAPP_CHATBOT_ENABLED` y `CALL_TRANSFER_ENABLED`: actívalos solo junto con
  sus valores requeridos. No actives WhatsApp sin un remitente.
- Voz, modo de saludo y políticas `ASSISTANT_MAX_PARTY_SIZE` y
  `MIN_BOOKING_NOTICE_MINUTES`, según las reglas del restaurante.
- `SALUDO_GRABACION=true` mantiene el saludo dinámico y no exige WAV. Si eliges
  `false`, añade un recurso de saludo y su WAV/variantes antes de desplegar.
- `TWILIO_VALIDATE_SIGNATURES` conserva el `false` del origen; revisa su valor
  junto con el host y los webhooks definitivos.

Los webhooks del número se configuran **en Twilio**, no en el panel:
POST a `/voice` para voz y a `/whatsapp/reply` para WhatsApp bajo la URL nueva.
No se han movido números ni webhooks del origen. La suscripción puede asignarse
más tarde desde el administrador; no es necesaria para configurar el tenant.

## Estado y publicaciones

El backend mantiene sus validaciones: `/health/live` responde 200;
`/health/ready` responde 503 porque el restaurante está inactivo. El mensaje
público genérico es `Database not ready`; los logs confirman
`RestaurantRuntimeError: Restaurante inactivo: la-chalana`. No es un error de
conexión ni de revisión de esquema. El login del personal estará disponible
al completar y activar la configuración; la ruta `chalana` ya está preparada.

El servicio lleva `alchify.co/onboarding=pending` en sus anotaciones de revisión.
El destino `all` del workflow omite únicamente ese alta marcada pendiente, sin
omitir otros servicios por fallos de salud. El administrador retira el marcador
al solicitar la revisión de una configuración activa; las publicaciones
posteriores incluyen La Chalana con las verificaciones habituales. El registro
servicio → Job también está incorporado al administrador y al workflow.

Se añadió `chalana` tanto al enrutamiento incorporado de la app como a la lista
completa de producción de Vercel, conservando las tres entradas existentes.
No se ha generado otra APK: las compilaciones nativas futuras incorporarán la
ruta nueva. La publicación y sus resultados se registran al final de este documento.

## Verificaciones y fuentes

- PostgreSQL: cero ubicaciones, mesas, horarios, excepciones, recursos, reservas,
  llamadas y membresías de suscripción para La Chalana; un único usuario activo
  `chalana`, con contraseña verificada sin imprimir su hash.
- Cloud Run: mismo digest del origen, 89 claves, configuración de servicio
  conservada y entorno original de Alchi Burger sin cambios.
- Bucket: cero objetos; Job: imagen y entorno coincidentes con el servicio nuevo.
- Backend, administrador y app: suites y builds registrados con la publicación.
  No se hicieron llamadas Live, envíos Twilio ni ejecuciones reales del Job para
  probar; el estado pendiente impide aún una prueba funcional de login/reservas.
- Guía vigente: [alta-nuevo-cliente.md](alta-nuevo-cliente.md).
  Referencia histórica: [implantacion-ronda14.md](implantacion-ronda14.md) y
  commits `aecb8b5`, `489d2b4`, `6ec0a19` y `19e4aca`.

## Publicación y comprobaciones locales

- Backend: `venv/Scripts/python.exe -m pytest -q`: **743 passed, 185 skipped**.
  Las pruebas PostgreSQL locales se omiten sin `TEST_DATABASE_URL`; GitHub
  Actions dispone de PostgreSQL efímero para ejecutar esa parte de la suite.
- Administrador: lint, typecheck y build correctos;
  `npm test -- --maxWorkers=2`: **109 passed**. La primera ejecución concurrente
  agotó el timeout de una prueba del parser PDF; la repetición con dos workers
  completó todas las pruebas sin cambiar su timeout ni implementación.
- App: lint, typecheck y export web correctos;
  `npm test -- --maxWorkers=2`: **70 passed**.
- El workflow de esta publicación ejecuta sus comprobaciones remotas. Los
  cambios backend son únicamente pruebas; no hay cambio de runtime que
  requiera reconstruir la imagen copiada o redesplegar los otros restaurantes.
- App y administrador se publican por su integración Git con `main`. La URL
  de La Chalana ya se añadió a la variable pública de producción de la app.

### Resultado remoto

- Commit de integración: `a9c9923e87bf7d15edf4f2c66d15d559d74b387b` en `main`.
- [GitHub Actions 38279340145](https://github.com/pabloacinas/Asistente-IA-Restaurantes/actions/runs/38279340145):
  **success**, backend **922 passed, 6 skipped** con PostgreSQL efímero.
  Las fases de construcción, migración y despliegue backend quedaron omitidas
  al tratarse de cambios de pruebas/documentación e integración frontend.
- App Vercel: `alchify-aplicacion-4zygw0e0u-alchify.vercel.app`, **READY**, con
  el commit anterior y alias `app.alchify.co`.
- Administrador Vercel: `alchify-administrador-njjfk0fgd-alchify.vercel.app`,
  **READY**, mismo commit y alias `admin.alchify.co`.
- Los tres servicios existentes respondieron **200** en `/health/ready`.
  La comprobación final de La Chalana confirma bucket vacío, 89 claves,
  digest correcto, Job sincronizado y variables originales de Alchi Burger
  sin cambios. La Chalana mantiene el 503 de readiness esperado por su estado
  inactivo; la activación y las pruebas reales de canales siguen pendientes.
