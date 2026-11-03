# RestaurantesBackend

Referencia revisada el 27/10/2026. Las revisiones citadas en las secciones de
funciones indican cuándo se introdujeron; no son una instrucción para fijar un
head antiguo. Consultar el modelo de datos y las migraciones actuales antes de publicar.

Backend FastAPI de restaurantes, con reservas y pedidos inmediatos en
`ALCHIFY_MODE=complete`. El modo `integrated` sigue en código como compatibilidad
obsoleta; no se utiliza para pedidos ni se recomienda para nuevas altas.

La revisión vigente se obtiene de Alembic y debe coincidir con
`Config.EXPECTED_SCHEMA_REVISION`; véase [modelo de datos](../../docs/modelo-de-datos.md).
La publicación normal aplica la migración global antes de los servicios.
Las políticas de solicitudes y límites de reservas admiten configuración en BD;
las políticas de pedidos proceden solo de `ORDERS_*` en el entorno.

Guías: [alta](../../docs/alta-nuevo-cliente.md), [arquitectura](../../docs/arquitectura.md),
[reservas](../../docs/reservas.md), [pedidos](../../docs/pedidos.md) y
[pruebas](../../docs/pruebas.md).

En llamadas, el modelo interpreta los datos y las ambigüedades de la conversación;
el servidor valida los argumentos y las operaciones, sin interpretar frases por
patrones. Las necesidades anotadas se incluyen una vez en el resumen habitual.

La transferencia al personal usa `transferir_a_camarero` con
`confirmado_por_cliente=true` cuando el cliente la pide o acepta expresamente.
`solicitar_confirmacion_transferencia` es opcional por compatibilidad; omitirla
no invalida una aceptación conversacional. Una transferencia rechazada no
activa el cierre del stream ni debe anunciarse como iniciada: la política de
respuesta descarta la locución posterior al rechazo y pide una recuperación.

Backend conversacional multi-restaurante. Una sola imagen se despliega en un
servicio de Cloud Run distinto por restaurante; cada servicio fija su tenant
mediante `RESTAURANT_ID` y comparte PostgreSQL con el resto.

Los comprobantes de WhatsApp usan una plantilla de ocho variables: la última
incluye las observaciones guardadas y la ayuda, o solo la ayuda si no hay notas.
El transporte valida también cancelaciones y los seis avisos de pedidos para
evitar que Twilio inserte ejemplos de aprobación por variables omitidas.
Antes de publicar, ejecutar la [auditoría de plantillas](../../docs/whatsapp-chatbot.md#auditoría-de-plantillas-antes-de-publicar).

## Planos de sala

La ocupación presencial se registra desde el panel Mesas mediante
`POST /api/v1/reservas/ocupacion`. Comparte los bloqueos de disponibilidad y
la finalización de reservas, sin datos de cliente ni notificaciones. Requiere
la migración `b7d0e1f2a3b4` antes del backend y la aplicación. Véase
`../../docs/reservas.md` para el contrato y la distinción en agenda y analítica.

Cada ubicación guarda dimensiones, versión e imagen opcional de su plano;
cada mesa guarda coordenadas opcionales en el lienzo. La migración
`f5b8c9d0e1f2` añade estos campos sin cambiar los contratos de reservas,
ubicaciones o inventario existentes. Debe aplicarse antes de publicar la
imagen backend y después la aplicación.

Los endpoints autenticados de modo completo son:

- `GET /api/v1/ubicaciones/{id}/plano`: dimensiones, versión, posiciones
  efectivas, `tiene_fondo`, `fondo_ancho` y `fondo_alto`.
- `PUT /api/v1/ubicaciones/{id}/plano`: multipart con `datos` (JSON:
  `version`, `ancho`, `alto`, `posiciones: [{pk,x,y,rotacion,sillas}]`, `quitar_fondo`) e
  `imagen` opcional. Requiere exactamente las mesas activas de la zona.
  Admite `fondo_ancho` y `fondo_alto` opcionales: omitir ambos conserva las
  medidas, ambos `null` restablecen el ajuste automático proporcional y dos
  valores finitos positivos configuran un tamaño independiente de la imagen
  original. Deben enviarse juntos, estar entre 1 y 10000. Requieren
  un fondo existente o una imagen enviada en ese mismo guardado. Quitar el
  fondo limpia sus medidas. La imagen se representa centrada; las medidas no
  cambian mesas, sillas ni dimensiones del lienzo.
- `GET /api/v1/ubicaciones/{id}/plano/fondo`: bytes privados de la imagen.
  La aplicación añade `?version=` para evitar combinar geometría antigua con
  una imagen de una edición posterior; un cambio concurrente devuelve 409.

Los fondos se guardan en `floor-plans/{RESTAURANT_ID}/` dentro del bucket
existente, o de `RESTAURANT_ASSETS_DIR` en desarrollo. No se registran como
documentos del asistente. Se validan los bytes y dimensiones reales de PNG,
JPEG y WebP estáticos (5 MB, 8192 px por lado, 32 megapíxeles).

Las posiciones y la referencia del fondo se confirman en una transacción;
si falla, se limpia la imagen nueva. El fondo antiguo se elimina después
del commit; una limpieza fallida queda registrada sin invalidar un guardado
ya confirmado. Un trigger de inventario invalida los borradores también ante
SQL administrativo y limpia posiciones al cambiar de zona. La renumeración
desde la API conserva las coordenadas. El plano se lee de PostgreSQL en cada
consulta: editarlo no requiere reiniciar Cloud Run.

La migración `d9f2a3b4c5e6` añade `mesas.plano_rotacion` (grados, 0–<360)
y `mesas.plano_sillas` (JSONB nullable). El GET devuelve giro y sillas efectivas
`[{id,x,y}]`; sus coordenadas son locales al rectángulo sin girar. Las coordenadas
`x/y` de mesa siguen siendo el origen de ese rectángulo y el giro usa su centro.
Omitir los nuevos campos al guardar conserva sus valores; `sillas: null` recupera
la distribución automática. Se valida una silla por plaza, IDs consecutivos
1..capacidad, coordenadas finitas, círculos fuera de la mesa y geometría completa
dentro del lienzo. El traslado restablece giro/sillas; un cambio de capacidad
regenera sillas conservando el giro; renumerar conserva toda la geometría.

La disponibilidad incorpora `sillas_ocupadas` por mesa. Las reservas se reparten
por número y PK sobre todas sus mesas; las ocupaciones manuales llenan todas
las plazas. Los conflictos futuros no colorean el instante consultado. No cambia
la disponibilidad por mesa ni admite reservas de sillas individuales.

Aplicar la migración antes del backend y después publicar la aplicación.
Actualizar las compilaciones Android/iOS para distribuir el editor táctil.

La migración `b3d6e7f8a9c0` añade `ubicaciones.plano_fondo_ancho/alto`
(nullable, unidades del lienzo) e invalida los borradores anteriores al upgrade.
Los fondos existentes mantienen su ajuste automático. Se guardan las medidas
en la misma transacción/versionado del plano; no se reescriben los bytes de la
imagen al redimensionarla. Los clientes antiguos que omiten estos campos los
conservan. Aplicar primero la migración, después el backend y la aplicación.


`DELETE /api/v1/mesas/por-pk/{pk}` elimina físicamente la mesa y sus asignaciones a
reservas en una transacción, incluso si estaba desactivada o tenía reservas.
Las reservas permanecen como registros sin esa mesa asignada. El administrador
usa la misma política al quitar una mesa y guardar. Se admite inventario vacío.

## Menú del día desde una foto

La aplicación permite seleccionar o fotografiar un menú, transcribirlo con
Vertex AI y revisarlo antes de guardar. El backend usa ADC y `GCP_PROJECT_ID`;
la identidad de Cloud Run necesita `roles/aiplatform.user`.
`GEMINI_MENU_MODEL=gemini-3.1-flash-lite` y `GEMINI_MENU_LOCATION=eu` son
independientes de los modelos de texto, voz y WhatsApp.

Contrato autenticado (sin `restaurant_id` en las peticiones):

- `GET /api/v1/ajustes/menu-del-dia`: documento actual o `null`.
- `PUT /api/v1/ajustes/menu-del-dia`: `{content, version}`; `version` es el
  SHA-256 leído o `null` para un menú inexistente. Devuelve el documento.
- `POST /api/v1/ajustes/menu-del-dia/transcribir`: multipart `imagen`;
  devuelve `{content, warnings}`. JPEG, PNG y WebP estáticos, hasta 5 MB,
  8192 px por lado y 32 megapíxeles. Se verifican los bytes reales.

La transcripción no guarda la foto ni modifica el contexto. Vertex tiene un
límite de 30 segundos y un único intento. Los logs solo incluyen tenant,
modelo, resultado y duración. Errores: imagen inválida (400), menú ilegible o
respuesta incompleta (422), proveedor no disponible/timeout (503).

Guardar escribe `context/menu_del_dia.md` (`text/markdown`) y desactiva el
TXT antiguo conservando su fila y archivo como respaldo. Si coexisten ambos,
la lectura prefiere el Markdown activo. Un conflicto devuelve 409 y no
sobrescribe el menú. Las nuevas conversaciones refrescan el contexto sin
reiniciar Cloud Run; las llamadas en curso conservan su prompt.

No cambia el esquema. Publicar primero el backend y después la aplicación.
La cámara nativa requiere recompilar la APK/iOS para incorporar los permisos.

## Fuentes de configuración

- `alchify/core/prompts.py`: composición del prompt general y del canal telefónico
  Live en un único módulo. El controlador de llamadas usa
  `build_live_system_instruction`; chat y WhatsApp conservan `crear_system_prompt`.
- PostgreSQL: restaurantes, mensajes, horarios, ubicaciones, mesas y manifiesto de recursos.
- Cloud Storage: prompt, instrucciones, documentos PDF/Markdown/texto y saludo WAV.
- Cloud Run: identidad del restaurante, bucket, configuración técnica y credenciales mediante variables de entorno.

Las plantillas externas insertan una sola vez `{documents_context}`,
`{specific_instructions}` y `{schedule_context}`. Los nombres de zonas deben
coincidir con las ubicaciones configuradas para cada restaurante. El manifiesto
de PostgreSQL y los checksums de los objetos deben mantenerse sincronizados.

El runtime carga una instantánea completa al arrancar. Si falta una dependencia
obligatoria, `/health/ready` no queda disponible. Los datos operativos
modificados desde la aplicación se guardan por restaurante en Cloud SQL y se
refrescan en cada instancia. Voz, saludo y transferencia se gestionan
exclusivamente desde el administrador en las variables de Cloud Run y quedan
sujetos a la revisión. Las columnas históricas `assistant_*` permanecen en el
esquema por compatibilidad, pero ya no alteran el runtime. El endpoint de
escritura `/api/v1/ajustes/asistente` ha sido retirado.

`ALCHIFY_MODE=integrated` delega las reservas conversacionales en
`INTEGRATED_PROVIDER`. CoverManager es el primer provider disponible y puede
probarse con `COVERMANAGER_TRANSPORT=mock`; ese transporte está prohibido en
producción.

## Modo asturiano de Alchi

`ALCHI_ASTURIAN_MODE=false` conserva la personalidad habitual. Al activarlo, el
backend añade al prompt una personalidad festiva de asturiano central y un
recordatorio final para la llamada Live. No se guarda en los recursos del
restaurante: apagar la variable recupera el comportamiento estándar sin editar
`prompts/system.md`.

## Lectura de horas en voz

El constructor `crear_system_prompt(..., modo_voz_live=True)` incluye las
instrucciones y ejemplos de lectura coloquial de horas para todos los
restaurantes. Live activa este modo automáticamente; no requiere subir
`LeerHoras.md` como documento de contexto. Las herramientas de reservas
conservan sus equivalentes `hora_para_voz` y `alternativas_para_voz`.

El horario estructurado se inserta una sola vez mediante `{schedule_context}`
o, si la plantilla no incluye ese campo, como sección adicional. No se mezcla
con `{documents_context}` ni con instantáneas de horario pasadas por el caller.

Tras desplegar esta versión se puede retirar el documento redundante desde la
gestión de documentos, que actualiza también el manifiesto. No basta con borrar
el objeto del bucket si continúa registrado como recurso activo.

## Cierre tras una gestión

`COLGAR_LLAMADA=false` hace que, tras registrar un pedido o crear, modificar o cancelar una reserva,
el asistente pregunte si puede ayudar con algo más y mantenga abierta la llamada.
Con `COLGAR_LLAMADA=true` conserva el cierre automático histórico. Las
transferencias a un camarero siguen cerrando el stream para que Twilio pueda
continuar con la transferencia.

## Saludo horario

Cuando `SALUDO_GRABACION=false`, el saludo pregrabado se elige según la hora local del restaurante: entre las
06:00 y las 12:59 usa `audio/buenos_dias`, entre las 13:00 y las 20:59,
`audio/buenas_tardes`; el resto del día, `audio/buenas_noches`. Cada carpeta
contiene `greeting_<voz>.wav`. Si una variante no existe, se usa como respaldo
`audio/greeting.wav`.

Con `SALUDO_GRABACION=true`, Gemini Live genera el saludo dinámico y no se
declara ni se carga ningún recurso `greeting_audio`. Esta variable y las de
voz y transferencia se configuran desde el administrador. Para cambiar al
saludo grabado debe existir un recurso WAV registrado y legible.

Live recibe el estado abierto/cerrado calculado con los horarios de apertura,
excepciones y zona del restaurante. Se actualiza al cambiar el estado durante
la llamada, sin herramientas ni anuncios de la hora. El cierre de apertura es
exclusivo; los límites de los horarios reservables de cocina se conservan.

## Cierre de turnos Live

Después de enviar `activity_end`, la salida y las herramientas se retienen
hasta reconocer entrada válida. `turn_complete` puede llegar antes que la
transcripción final: el controlador mantiene la recepción activa y reutiliza
la tarea de recuperación de audio incomprensible para dar un margen interno
de 400 ms. Una herramienta pendiente también inicia ese margen para no dejar
al SDK esperando indefinidamente; el primer cierre establece el margen final.
La transcripción cancela la recuperación y libera los mensajes retenidos,
incluido su cierre. Si no llega texto, se rechazan las herramientas pendientes
y se usa la petición de repetición existente. La escucha se reabre al terminar
esa locución, nunca silenciosamente por ausencia de transcripción. No añade
variables de entorno ni modifica la espera inicial o el detector de silencio.

## Diagnóstico de llamadas

### Espera de respuesta y recuperación

Una intervención válida dispone de un presupuesto técnico de ocho segundos para
recibir audio autorizado para reproducción. Incluye el envío real de resultados
de herramientas y la generación de Gemini; se pausa durante la ejecución local
de herramientas y no se reinicia por texto ni rondas adicionales. No cambia los
silencios, el umbral RMS ni las variables de espera de entrada del cliente.

Al agotarse, se cancela la sesión bloqueada y se utiliza el único intento de
reconexión compartido con los errores de transporte. Los timeouts abren una
sesión nueva, sin reanudar la generación anterior. Se conservan el orquestador,
la idempotencia y el estado público del pedido; una operación local pendiente
termina antes de reconstruir el contexto. No se permiten nuevas escrituras
durante la locución de recuperación, hasta recibir otro turno válido del cliente.

La conexión de recuperación y su primera respuesta comparten otros ocho segundos.
Si fallan, el aviso `alchify/telephony/assets/error_conexion.wav` se reproduce por
Twilio y el cierre espera su marcador de reproducción. El WAV español es PCM16
mono a 8 kHz, generado una sola vez offline; no requiere sintetizador, Storage
ni Gemini en runtime. Un pedido ya registrado permanece registrado.

Tres fallos con la misma herramienta, argumentos y estado en un único turno
activan esta misma recuperación, sin aumentar el número de reconexiones ni
reiniciar el presupuesto. Una nueva intervención transcrita permite reintentar.
El aviso atribuye el fallo al procesamiento, conserva la última transcripción
y no afirma que el cliente sea inaudible. Un rechazo inicial de pedido sin
borrador no deja activo el bloqueo de reservas (regresión de la llamada 405).

Los diagnósticos `tool_execution_started/finished`, `tool_send_started/finished`,
`provider_first_audio`, `response_audio_ready` y `live_recovery_exhausted` permiten
separar ejecución local, envío, recepción y retención. Incluyen llamada, turno y
sesión, sin argumentos de herramientas ni contenido adicional del cliente.

Los eventos estructurados en Cloud Logging incluyen `restaurant_id`,
`call_sid`, `stream_sid`, `call_id`, revisión, proveedor, modelo, región y
fase. Los errores conservan tipo, código, motivo de cierre, campos de Google
RPC, identificador de petición y `retry-after` cuando el SDK los entrega.
Un mensaje `Resource exhausted` sin detalle de cuota no se interpreta como
prueba de que se agotó la cuota del proyecto.

Se registran conexión y reconexión, resultados de herramientas, apertura de
escucha, peticiones de repetición, cierre y decisión/resultado de transferencia.
Los contadores distinguen frames recibidos, descartados, audio activo/silencioso,
PCM entregado al adaptador, transcripciones finales y audio de salida. No
identifican música ni certifican la calidad acústica: no se guarda audio ni se
incluyen transcripciones, teléfonos o credenciales en estos nuevos eventos.
Los diagnósticos anteriores a `/media` también se incorporan a `log_real`.

Ejemplo de filtro en Logs Explorer (añadir el servicio y rango horario):

```text
resource.type="cloud_run_revision"
jsonPayload.call_sid="CA..."
```

`live_session_failed` muestra la fase y el detalle recibido; `live_task_failed`
separa envío de audio y recepción; `transfer_post_stream_decision` explica
por qué Twilio recibe Dial o Hangup. Los errores usan severidad `ERROR`.

## Desarrollo

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env
docker compose up -d postgres
alembic upgrade head
```

Para recursos locales se puede configurar `RESTAURANT_ASSETS_DIR`; producción
exige `RESTAURANT_ASSETS_BUCKET` y usa Application Default Credentials.

El manifiesto aplica los datos del restaurante sin DDL. El alta completa también
requiere registrar servicio/Job en el workflow y administrador, enrutamiento de la
app, canales y tareas periódicas; no queda terminada con el bootstrap:

```powershell
$env:RESTAURANT_ID = "mi-restaurante"
python scripts/bootstrap_restaurant.py scripts/restaurant.manifest.example.json
python -m alchify.database.seed
```

El segundo comando crea el usuario inicial indicado por `INITIAL_APP_USERNAME`
y `INITIAL_APP_PASSWORD`. Para los tres restaurantes de demostración también
inserta, solo si faltan, los ejemplos de plan descritos más abajo.

## Ejecución y pruebas

```powershell
uvicorn alchify.telephony.server:app --host 0.0.0.0 --port 8080
python -m pytest -q
```

Las pruebas PostgreSQL requieren una URL cuyo nombre de base contenga `test` o
`pytest`:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://.../alchify_test"
python -m pytest -q tests/test_postgresql_migration.py tests/test_multirestaurant.py
```

Consulta [multi-restaurant.md](../../docs/multi-restaurant.md) para migración,
onboarding, despliegue, seguridad y rollback.

Consulta [build.md](../../docs/build.md) para publicar producción mediante la skill
`build` de Codex.

Consulta [planes-y-consumo.md](../../docs/planes-y-consumo.md) para configurar planes,
ciclos, add-ons, mediciones y pools compartidos. Los planes son informativos y
no bloquean voz ni mensajería. El administrador gestiona los cobros Stripe del
servicio Alchify; el pedido de comida solo admite pago presencial.

## Configuración agrupada y duración

`MIN_BOOKING_NOTICE_MINUTES` fija la antelación mínima para confirmar reservas
automáticas por voz y WhatsApp en `complete` e `integrated`. Ausente, vacío o
`0` conserva el comportamiento actual. Por ejemplo, `60` impide confirmar una
llegada dentro de media hora y busca alternativas desde la primera hora en
punto o media hora que cumpla el mínimo. Se comprueba de nuevo al confirmar.
También aplica al cambiar fecha u hora, pero no a cambios que las conserven,
reservas del personal ni solicitudes de confirmación manual. Véase [reservas.md](../../docs/reservas.md).

El catálogo de entorno distingue producción, desarrollo y opciones avanzadas. El administrador muestra etiquetas y descripciones en español. MESSAGE_CHANNEL es el único ajuste del canal de comprobantes; MESSAGE_MODEL y MAX_MENSAJES_HISTORIAL se han retirado. La duración y el máximo general de reservas proceden exclusivamente de PostgreSQL; ASSISTANT_MAX_PARTY_SIZE mantiene el límite independiente del bot.

Para trasladar la duración histórica antes de retirar sus variables, scripts/transfer_reservation_duration.py ofrece vista previa por defecto y --apply, con --operator, --source-revision y --batch-id. Usa exclusivamente Config.RESTAURANT_ID, bloquea el restaurante y audita antes/después en la misma transacción. No crea tablas ni modifica reservas existentes.

## Fechas y zonas horarias

Los instantes se persisten y transportan en UTC y se muestran en la zona del
dispositivo. Los horarios y entradas de reserva siguen el calendario del
restaurante. Véase [la política de fechas](../../docs/politica-fechas.md).

## Límites de reservas del asistente

Cada llamada de Twilio admite una sola alta, incluida una solicitud pendiente.
Una reconfirmación consulta esa misma reserva y las modificaciones y
cancelaciones conservan el límite de la llamada. Para una segunda alta se
requiere otra llamada. La protección usa el restaurante y el `CallSid` en
PostgreSQL y persiste al reconectar el audio. Si el proveedor externo no devuelve
un resultado concluyente, el alta queda bloqueada hasta verificar el resultado.


La migración `a2c5d6e7f8b9` permite editar desde Configuración general (app) y Restaurantes → Configuración (administrador) el máximo inclusivo de personas por reserva del asistente (llamadas y WhatsApp; 0 desactiva el límite) y la antelación mínima de reserva automática en minutos. Desactivarla aplica 0 conservando los minutos. Se heredan las variables de entorno hasta la primera edición: el umbral histórico ASSISTANT_MAX_PARTY_SIZE=20 equivale a máximo 19. No cambia el máximo general del restaurante. Los ajustes se consultan en cada operación, se auditan y rechazan ediciones concurrentes. El personal y las solicitudes pendientes de aprobación mantienen sus reglas. Publicar migración/backend antes de las interfaces.

La migración `c4e7f8a9b0d1` permite ampliar el fondo más allá del lienzo,
con un máximo de 10000 unidades por lado. Permanece centrado y se recorta
visualmente lo que excede el plano; mesas, sillas y lienzo conservan su geometría.
Publicar primero migración y backend, después la aplicación.

La migración `d5f8a9b0c1e2` añade desplazamientos `plano_fondo_x/y`
(default 0). GET/PUT del plano exponen `fondo_x/y`, relativos al centro,
entre -10000 y 10000. Omitirlos conserva su valor; quitar el fondo los
restablece. El editor ofrece flechas para mover la imagen, Centrar fondo
y Ampliar vista del plano para ocupar el panel central conservando el
borrador y los controles. Guardar/Cancelar incluye el desplazamiento.

## Pedidos para recoger y a domicilio

El dominio `alchify/pedidos` valida carta estructurada, importes, horario de cocina
y confirmación del cliente. Voz y el chatbot de WhatsApp comparten ese servicio,
con propuestas y presentación propias de cada canal. La carta operativa se mantiene
desde la aplicación; los documentos siguen siendo contexto. Se entrega con ambas
modalidades desactivadas y políticas exclusivamente de entorno. Véase
[Pedidos](../../docs/pedidos.md) para estados, mensajes, activación y despliegue.


## Carta y disponibilidad para pedidos

La carta fija se lee exclusivamente de `productos_pedido`. Cada conversación nueva
recibe todos los productos activos con IDs, descripciones, aliases, precios y
`disponible_para_pedidos`, también si las modalidades están apagadas. WhatsApp
refresca este bloque por turno; voz al abrir o reconstruir sesión. El catálogo no
se trunca con la documentación general y un fallo de lectura no se presenta como
una lista vacía. `consultar_carta_pedidos` permite refrescar la vista habilitada
para pedidos. El menú del día conserva su documento y edición independientes.

Las rutas antiguas `context/carta.md` y `context/carta-bebidas.md` ya no entran en
el contexto ni son recursos requeridos por el runtime. La retirada operativa y
las importaciones de Caprichos se describen en
[la guía de transición](../../docs/carta-canonica-2026-10-27.md).

El borrador valida líneas antes de pedir otros datos; acepta objetos o sus
representaciones JSON válidas y conserva las líneas anteriores ante una
sustitución inválida. Los errores añaden `errores` (campo y motivo),
`productos_no_disponibles` (ID, nombre del tenant y motivo) y `pedido_actual`.
Las respuestas de preparación de pedido no disparan una regeneración correctiva
interna; el modelo continúa con el resultado estructurado. Un registro fallido
conserva la protección correctiva de audio. Las confirmaciones y la
revalidación transaccional permanecen obligatorias.

La carta puede incluir productos que no se sirven para recogida ni domicilio.
`activo` indica que el producto sigue vigente; `disponible_para_pedidos` permite
incluirlo en pedidos únicamente si también está activo. En Ajustes → Carta se
editan ambos indicadores por separado. Los productos nuevos tienen el segundo
desmarcado; la migración `b9d2e3f4a5c6` habilita los existentes para conservar su
comportamiento. Editar desde un cliente anterior que omite el campo conserva
su valor. El asistente solo consulta productos habilitados y el backend vuelve
a comprobarlos al registrar. Desmarcar un producto no cambia pedidos históricos.
Publicar la migración global antes del backend y después la aplicación.
