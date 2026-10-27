# Implantación de Ronda 14: caso real y plantilla para el siguiente restaurante

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

Este documento registra el alta de la **demo de Ronda 14 (Avilés)** realizada el
25 de septiembre de 2026. Finalmente no se convirtió en cliente y sus recursos
operativos se retiraron ese mismo día. Los identificadores y rutas siguientes
son históricos; **no deben usarse como servicios activos**. Para el
procedimiento genérico y vigente, consultar también
[alta-nuevo-cliente.md](alta-nuevo-cliente.md), [multi-restaurant.md](multi-restaurant.md)
y [build.md](build.md).

## Piezas que se crearon durante el alta (ya retiradas)

| Pieza | Identificador / fuente de verdad |
| --- | --- |
| Tenant en PostgreSQL | `ronda14` (base compartida `alchify`) |
| Cloud Run | `alchify-ronda14`, región `europe-southwest1` |
| Bucket | `gs://alchify-ronda14-assets` |
| App de personal | usuario `ronda14`, enrutado al backend de Ronda 14; la contraseña no se documenta aquí |
| Configuración física y recursos | `Restaurantes/RestaurantesBackend/scripts/ronda14.manifest.json` |
| Documentos versionados | `Restaurantes/RestaurantesBackend/scripts/ronda14-assets/` |
| Pruebas de alta | `Restaurantes/RestaurantesBackend/tests/test_ronda14_onboarding.py` |
| Publicación | `.github/workflows/deploy-backend.yml` y proyecto Vercel de la app |

La URL usada en la demo fue
`https://alchify-ronda14-os6f3lu2qa-no.a.run.app`. Su webhook de voz es
`/voice` y el de mensajes entrantes de WhatsApp es `/whatsapp/reply`, ambos
mediante `POST`. La URL de Cloud Run se debe volver a consultar antes de
configurar un número para otro cliente; no se debe derivar de este ejemplo.

## Cómo se hizo, en orden

1. **Levantamiento y contraste.** Se examinaron los documentos entregados por
   el usuario en `C:\Users\Usuario\Desktop\Ronda14`, el esquema de contexto de
   Caprichos Salinas y las páginas oficiales de la sede de Avilés, carta y
   menús de grupo. Se separaron hechos comprobados de datos no confirmados:
   precios y alérgenos no se infieren, y los festivos se remiten al restaurante
   si no hay una excepción configurada. Antes de repetir este paso, pedir la
   carta oficial de alérgenos y confirmar los horarios con el local.
2. **Reglas operativas sin ambigüedad.** Se decidió que el turno de viernes y
   sábado de las 21:00 termina a las 22:45, dejando paso al de las 23:00. La
   duración estructurada es 105 minutos. Se crearon dos zonas, Mesa baja y
   Mesa alta, con 8 y 5 mesas respectivamente (13 en total, 50 plazas). La
   capacidad manual máxima es 50; el asistente deriva los grupos de 9 o más.
   Los horarios están tanto en `context/horario.md` como en los 22 periodos
   `opening`/`kitchen` del manifiesto: lunes cerrado, martes a jueves
   13:00–16:00 y 20:30–23:00, viernes y sábado hasta las 23:30, domingo solo
   13:00–16:00. Esta duplicación se comprobó con pruebas para evitar que voz y
   agenda discrepasen.
3. **Paquete de contexto.** Se prepararon cinco objetos Markdown:
   `prompts/system.md`, `instructions/restaurant.md`, `context/ronda14.md`,
   `context/carta.md` y `context/horario.md`. El manifiesto declara rutas,
   orden y obligatoriedad. No se subieron WAV: con `SALUDO_GRABACION=true` el
   saludo es dinámico y el runtime no exige `greeting_audio`. Si se desactiva
   ese modo, sí debe existir un WAV válido. El nombre hablado quedó en
   «Ronda 14»; «Avilés» solo distingue la sede cuando hace falta.
4. **Pruebas antes de producción.** Se añadieron regresiones para identidad,
   recursos sin WAV, aforo y zonas, horario semanal, duración 21:00–22:45,
   derivación de grupos grandes, plan comercial, enrutamiento del login y
   presencia del servicio en el workflow. También se probaron ambos modos de
   saludo. La verificación local del alta incluyó `python -m pytest -q` en
   backend, lint/typecheck/tests/export web en la app, y lint/build en la web
   pública. Las pruebas con PostgreSQL requieren una base cuyo nombre contenga
   `test` o `pytest`, nunca la de producción.
5. **GCP: bucket y datos.** Se creó el bucket regional con acceso uniforme y
   permiso de objetos para la cuenta de runtime, se subieron los cinco objetos
   y se comprobó que no hubiera rutas `audio/`. Mediante un Cloud SQL Auth
   Proxy temporal se aplicó el manifiesto de forma idempotente: restaurante,
   zonas, mesas, periodos y recursos. Se creó el usuario de la app con hash
   Argon2, sin registrar la contraseña ni el hash preparado en Git. No hizo
   falta una migración Alembic: se reutilizó el esquema compartido vigente.
6. **Plan comercial.** Se registró una suscripción mensual informativa
   `Complete + Chatbot WhatsApp + SMS`: 119,99 €/mes por 200 minutos y 100
   avisos WhatsApp; 29,99 €/mes por 200 mensajes de chatbot; 19,99 €/mes por
   100 SMS. Total fijo: 169,97 €/mes. El registro comercial no habilita por
   sí mismo los canales ni procesa cobros. `SMS_ENABLED=false` quedó a la
   espera de las variables que iba a introducir manualmente el usuario.
7. **Cloud Run y canales.** Se clonó la configuración de la revisión lista de
   Alchi Burger y se cambió únicamente lo propio del tenant: ID, nombre,
   bucket, host público, duración de 105 minutos, límite conversacional de 9
   y modo asturiano desactivado. Se conservaron el resto de credenciales,
   modelos y ajustes Twilio. Ronda recibió `ALCHIFY_MODE=complete`,
   `MESSAGE_CHANNEL=whatsapp`, `WHATSAPP_ENABLED=true` y
   `WHATSAPP_CHATBOT_ENABLED=true`. El remitente WhatsApp compartido se retiró
   de Alchi Burger y allí se desactivaron canal y chatbot en una revisión
   coherente. Para esta demo se mantuvo `TWILIO_VALIDATE_SIGNATURES=false` por
   decisión explícita; **no trasladar esa excepción automáticamente** a un
   cliente real. Antes de reutilizar un número, verificar remitente, webhooks,
   cuenta, firma y consentimiento con el propietario del número. No se probó
   una conversación WhatsApp real antes del cambio manual de webhooks.
8. **App, web y publicación.** Se añadió `ronda14` a la tabla incorporada de
   `AlchifyAplicacion/Web/src/config/restaurants.ts` y a la lista completa de
   `EXPO_PUBLIC_RESTAURANTS_JSON` en Vercel, conservando los demás tenants.
   También se añadió al destino individual y a `all` del workflow; la web
   pública pasó a etiquetar como Ronda 14 el contacto en directo. El commit de
   alta fue `aecb8b5`; GitHub Actions publicó la misma imagen en los cuatro
   servicios y Vercel publicó app y web. La primera ejecución tropezó con
   permisos de IAM: la cuenta de despliegue no podía fijar `run.invoker`
   público en el servicio nuevo. Tras conceder el permiso correspondiente y
   repetir el workflow, terminó correctamente. Para la siguiente alta,
   comprobar ese permiso **antes** de publicar.
9. **Comprobación desplegada.** Se verificaron `/health/live` y
   `/health/ready`, la carga sin WAV, el login dirigido solo a Ronda 14, el
   aislamiento frente a Alchi Burger, las dos zonas y operaciones de crear,
   modificar y cancelar reservas de prueba sin notificaciones. Se comprobó
   especialmente que 21:00 libera la mesa a las 22:45 y que 23:00 queda
   disponible. También se revisó que Alchi Burger siguiera listo tras ceder
   WhatsApp. Estas pruebas no sustituyen una llamada real ni la aceptación del
   restaurante.
10. **Ajuste tras una llamada de prueba.** El log mostró una selección errónea
    de la herramienta de hora cuando el usuario preguntó por el restaurante;
    no fue un fallo de transporte. Se añadió una guarda que solo permite la
    consulta de hora ante una pregunta temporal pertinente, con una respuesta
    correctiva si se rechaza. El saludo se acortó a «Buenos días/tardes/noches.
    Gracias por llamar a Ronda 14. ¿En qué puedo ayudarte?». El commit de
    corrección fue `489d2b4`. Sus pruebas y el despliegue terminaron bien,
    pero no quedó documentada una nueva llamada real posterior a la corrección.

## Qué simplificar en la próxima alta

- Empezar por una ficha de datos confirmados: nombre hablado y comercial,
  sede, contacto, horarios ordinarios y especiales, duración de mesa, zonas,
  capacidades, umbral de derivación, carta, menús y alérgenos. Marcar lo
  desconocido en vez de rellenarlo por intuición.
- Crear un manifiesto y un directorio de cinco recursos como plantilla,
  ajustando el número de documentos al material disponible. Comparar
  explícitamente el horario textual con los periodos estructurados. No copiar
  credenciales, remitentes o la excepción de firmas de Ronda 14 sin una
  decisión expresa para el nuevo cliente.
- Preparar un conjunto pequeño de pruebas específicas antes del despliegue:
  apertura/cierre, solapes, grupos, contexto, saludo sin WAV, login y plan.
  Ejecutar después las suites normales de los componentes afectados.
- Separar aprovisionamiento (bucket, IAM, datos, usuario, servicio) de
  publicación de código. Verificar de antemano los permisos de la cuenta de
  despliegue sobre el nuevo servicio y confirmar que el workflow `all` no
  sobrescribirá valores particulares de otros restaurantes.
- Actualizar la lista **completa** de restaurantes en Vercel y reconstruir la
  app. Comprobar que el usuario nuevo llega solo a su backend. Dejar Twilio
  para el final: validar URLs y estado `ready` antes de mover los webhooks.
- Hacer una llamada de aceptación tras el último cambio de prompt o runtime;
  una batería verde no demuestra que el saludo o el uso de herramientas suene
  natural. Registrar el resultado y las acciones pendientes.

## Baja de Ronda 14 — 25 de septiembre de 2026

La retirada fue solicitada expresamente después de que la demo no se
convirtiera en cliente. Se comprobaron los identificadores antes de cada
borrado, sin tocar los servicios, buckets o datos de los otros restaurantes.

1. Se retiró `ronda14` de la configuración de producción
   `EXPO_PUBLIC_RESTAURANTS_JSON` en Vercel, conservando Alchi Burger y las
   dos sedes de Caprichos. La nueva compilación de la app se activa con la
   publicación Git de esta baja.
2. En Twilio, el remitente WhatsApp compartido terminaba en `0593` y apuntaba
   a `/whatsapp/reply` de Ronda. Se vació ese webhook y se sustituyeron el
   texto, dirección, descripción y web de Ronda en su perfil por datos
   genéricos de Alchify. El remitente y el número **no se borraron** porque
   son recursos compartidos; eliminarlos exigiría registrar de nuevo el
   número en WhatsApp. Al revisar el número de voz, su webhook ya apuntaba a
   una URL de ngrok ajena a Ronda y se dejó intacto. La web pública ya no
   invita a llamar ni escribir a ese número como demo en directo; mantiene las
   demostraciones interactivas y grabadas.
3. Se eliminó el servicio Cloud Run `alchify-ronda14`. Una consulta posterior
   devolvió «servicio no encontrado».
4. Mediante el proxy temporal de Cloud SQL, una transacción eliminó el tenant
   `ronda14` y sus filas dependientes por las FK `ON DELETE CASCADE`. Antes
   había 13 llamadas, 6 reservas, 13 mesas, 22 periodos de horario, 5 recursos
   y un usuario de app, además de sesiones, notificaciones y consumo de la
   demo. Se eliminó aparte la única suscripción del plan
   `complete-ronda14` y después ese plan y sus componentes; se verificó que
   no estuvieran compartidos por otro restaurante. Una conexión nueva confirmó
   cero filas con `restaurant_id='ronda14'`, cero suscripciones y cero planes
   con ese identificador. No se cambió el esquema ni se ejecutó Alembic.
5. Se borraron los cinco objetos del bucket `alchify-ronda14-assets` y el
   bucket. Una consulta posterior devolvió HTTP 404. El proxy temporal de
   Cloud SQL se detuvo y se eliminó el ejecutable descargado para esta tarea.
6. Del código se retiraron el manifiesto, los cinco documentos versionados y
   las pruebas específicas de Ronda; del workflow, el aprovisionamiento y el
   destino `ronda14`; del seed comercial, su plan; y de app y web, la ruta de
   login y el contacto directo. Se mantuvo la prueba genérica de saludo sin
   WAV con un identificador ficticio. Las instrucciones genéricas de alta
   siguen disponibles para el próximo restaurante.

Verificación local previa a publicar: backend `373 passed, 98 skipped`; app
lint, typecheck, `28 passed` y exportación web correctos; web pública lint
sin errores (156 advertencias preexistentes) y build correcto. La verificación
remota del commit de baja y de los deployments se registra a continuación.

El historial Git conserva los commits de la implantación y esta crónica; no
se reescribió. La carpeta original aportada por el usuario en el escritorio
no se borró. Los backups normales de la instancia Cloud SQL compartida pueden
retener temporalmente datos anteriores de Ronda 14; no se eliminan backups
compartidos porque eso afectaría la recuperación de los demás restaurantes.

### Publicación y comprobación final

- Commit de baja: `6ec0a19b5b2dba7eb5a024d7dcbb69639478b4ff` en `main`.
- GitHub Actions: ejecución `36131672005`, resultado `success`. Publicó la
  imagen etiquetada con ese commit en Alchi Burger, Caprichos Oviedo y
  Caprichos Salinas. No hizo falta migración de esquema. Los tres servicios
  quedaron `Ready` y respondieron `200` en `/health/live` y `/health/ready`.
- Vercel: `alchify-aplicacion-hyhvlq7yi-alchify.vercel.app` y
  `alchify-85aepngg6-alchify.vercel.app` quedaron en estado `Ready`. La
  variable de producción de la app contiene solo los tres restaurantes
  conservados; el paquete JavaScript servido en `app.alchify.co` no contiene
  `ronda14`. La portada de `www.alchify.co` respondió `200` y ya no incluye
  el nombre de Ronda ni la invitación al WhatsApp en directo.
- Una revisión posterior confirmó que el remitente WhatsApp compartido seguía
  `ONLINE`, pero sin callback hacia Ronda ni datos de Ronda en su perfil. El
  servicio Cloud Run y el bucket de Ronda siguieron sin existir tras la
  publicación; el tenant y el plan comercial seguían ausentes en Cloud SQL.
