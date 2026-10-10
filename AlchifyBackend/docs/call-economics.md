# Economía auditable por llamada

## Qué se registra

Cada llamada finalizada mantiene un resumen en `call_economics`, las líneas
económicas en `call_cost_components` y cada observación de consumo de Gemini
Live en `call_ai_usage_events`. `call_cost_summary` facilita una consulta SQL
por `CallSid`. Todos los importes son `NUMERIC`; el ledger conserva importe y
moneda nativos además del importe convertido a EUR cuando existe cotización.

El cierre de audio nunca espera a Twilio ni a Cloud Billing. La primera fase
 guarda duración local, usage metadata bruto, modelo/región/revisión y una
 atribución local de runtime. El endpoint privado
 `POST /internal/v1/economia/reconciliar` procesa los precios eventuales con
 backoff, fuera del WebSocket y del cierre de Twilio.

## Componentes y exactitud

* **Twilio Voice/Messaging (`provider_actual`)**: se lee `price`, `price_unit`
  y `duration` del recurso REST una vez terminada la llamada. También se leen
  legs hijos (transferencias) y mensajes de la outbox vinculados por
  `notification_events.source_call_id`. Twilio puede tardar; el estado queda
  `pending/partial` hasta que aparece el precio.
* **Gemini Live (`usage_calculated`)**: el SDK instalado expone
  `LiveServerMessage.usage_metadata`. Se conserva el payload completo y se
  normalizan contadores de texto/audio/vídeo, caché, tools, thoughts y total.
  Si el SDK entrega acumulados, se almacenan deltas para no facturar dos veces;
  una reconexión es otra sesión y sus deltas se suman. El prewarm del saludo
  puede empezar antes de existir la fila de llamada: ese uso se conserva en
  memoria y se vincula al id real al abrirse `/media`. Si falta el desglose por
  modalidad o la tarifa de una modalidad usada, la llamada queda `partial`.
* **Cloud Run (`allocated_estimate`)**: en cada instancia se mide tiempo de
  proceso activo y se reparte cada intervalo entre las llamadas concurrentes.
  Se aplican las tarifas versionadas de CPU/memoria y la tarifa por request de
  la región. No es un coste directo exacto (Cloud Run factura instancia, no
  llamada); el snapshot incluye servicio, revisión, región, CPU, memoria y
  concurrencia para reconciliarlo con Monitoring/Billing.
* Cloud SQL, Logging, Monitoring, Secret Manager, Storage y Artifact Registry
  son compartidos/fijos para esta arquitectura y no se mezclan en
  `total_call_cost`. Si se configura un componente variable adicional, se
  añade como línea con su exactitud explícita.

`total_call_cost` es voz + infraestructura asignada; no incluye mensajería.
`interaction_total_cost` añade `linked_messaging_cost`.
Los campos `reconciled_total_call_cost`/`reconciled_cost_per_minute` y
`call_cost_components.cost_basis = 'net'` están reservados para una futura
importación de Billing con créditos/impuestos reales; nunca sustituyen el
bruto publicado que se conserva con `cost_basis = 'gross'`.

## Tarifas

La migración siembra en `pricing_catalog` las tarifas publicadas vigentes para
Vertex Gemini 2.5 Flash Live, Gemini Developer API `gemini-3.8-live` y Cloud
Run request-based en `europe-southwest1`. Las llamadas se etiquetan como
`vertex-ai-live` o `gemini-api-live`; las segundas usan el ámbito `global`.
Cada línea conserva URL, hash/version y fecha efectiva; no hay tarifas
desperdigadas en el código. Para actualizar una tarifa se inserta una nueva
fila con `effective_from` y fuente, sin editar datos históricos. La conversión USD→EUR se carga desde ECB mediante
`refresh_fx_rate` en el reconciliador; ECB publica USD por EUR, por lo que el
ledger almacena explícitamente su inversa (EUR por USD). Si ECB no responde,
se conservan los importes USD y el resumen permanece parcial; un lote posterior
rellena EUR sin volver a ejecutar la llamada.

El selector intenta modelo/región exactos, modelo con región NULL, modelo NULL
con región exacta y ambos NULL, en ese orden. Cada candidato debe pertenecer al
mismo proveedor/servicio/métrica y estar vigente al cierre original de la llamada.
Una región genérica no obliga a que el modelo también sea genérico.

Las tablas oficiales de Vertex y Gemini Developer API publican tarifas
separadas por modalidad. Los modelos sin una fila vigente en el catálogo no se
valoran con la tarifa de otro proveedor o modelo: permanecen `partial` hasta
que se añada su precio versionado. `cached_tokens` y
`cache_tokens_details` se conservan para auditoría, pero no se cobran dos veces
si el catálogo no publica una tarifa específica. Fuentes: [Vertex AI Generative
AI pricing](https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing)
y [Gemini Developer API pricing](https://ai.google.dev/gemini-api/docs/pricing).

## Consultas y reconciliación

```sql
SELECT * FROM call_cost_summary WHERE call_sid = 'CA...';
SELECT provider, SUM(reporting_amount)
FROM call_cost_components
WHERE calculated_at >= date_trunc('month', now())
GROUP BY provider;
```

En producción queda un Cloud Run Job y un Cloud Scheduler por restaurante:
`alchify-economics-reconcile-alchiburger`,
`alchify-economics-reconcile-caprichos-oviedo` y
`alchify-economics-reconcile-caprichos-salinas` (con sus programaciones `-daily`). Cada
uno usa solo las credenciales Twilio del servicio correspondiente y se ejecuta
una vez al día: Alchi Burger a las 03:00, Oviedo a las 03:05 y Salinas a las
03:10, hora de Madrid. Así no se añade latencia al servicio de voz ni se expone un
endpoint de reconciliación a Internet. Manualmente se puede ejecutar
`python scripts/reconcile_call_economics.py --limit 200` con las mismas
variables de entorno del servicio. El workflow de despliegue sincroniza la
imagen y las variables del servicio con su Job económico y comprueba que
coincidan. Los cambios de variables hechos desde el administrador también
sincronizan el Job; si aparece un aviso de fallo en ese paso, las llamadas no
se reconciliarán hasta corregir la configuración del Job.
El workflow falla si falta alguno de los Jobs asociados a los servicios
seleccionados; deben provisionarse antes de publicar. Cada Job usa una tarea,
`python scripts/reconcile_call_economics.py --limit 200`, conexión Cloud SQL y
cuenta de servicio con `roles/cloudsql.client`. Cloud Scheduler está en
`europe-west1`, usa `0 3 * * *`, `5 3 * * *` y `10 3 * * *`, respectivamente,
con zona `Europe/Madrid`, y llama por POST al endpoint
`https://run.googleapis.com/v2/projects/PROJECT/locations/europe-southwest1/jobs/JOB:run`
con OAuth de una cuenta autorizada con `roles/run.invoker` sobre el Job.

Programmable Voice puede estar regionalizado. El reconciliador usa
`TWILIO_VOICE_REGION`, `TWILIO_VOICE_EDGE`, `TWILIO_VOICE_ACCOUNT_SID`,
`TWILIO_VOICE_API_KEY_SID` y `TWILIO_VOICE_API_KEY_SECRET` para consultar la
Processing Region primaria, y conserva US1 como fallback histórico. Para IE1
la combinación esperada es `region=ie1` y `edge=dublin`, con API Key creada
en IE1. SMS, WhatsApp y validación de webhooks siguen usando las credenciales
generales `TWILIO_ACCOUNT_SID`/`TWILIO_AUTH_TOKEN`.

`Call.price` es la fuente por llamada marcada `provider_actual`. Si aún viene
vacío, se registra temporalmente la tarifa del Pricing API como
`usage_calculated` y la llamada continúa en reintento hasta que el componente
pueda actualizarse a precio real.

Para una comprobación operativa sin payloads sensibles está disponible
`python scripts/report_call_economics.py --limit 10`.

El 10 de octubre de 2026 se retiraron los Jobs históricos
`alchify-economics-backfill` y `alchify-migrate`. El Job de migraciones activo
es `alchify-migrate-economics`. Los scripts de mantenimiento siguen disponibles
para operaciones explícitas. La conciliación diaria procesa hasta 200 registros
por ejecución; si el volumen supera ese límite o quedan precios pendientes de
Twilio, harán falta lotes posteriores antes de dar el mes por definitivo.

## Backfill y limitaciones

`python scripts/backfill_call_economics.py --limit 500` crea resúmenes usando
solo fechas/duración de `llamadas` y después consulta Twilio. No inventa tokens
de Gemini ni runtime histórico; esas llamadas quedan `partial` y muestran solo
los componentes verificables. Usage metadata se captura desde mensajes futuros;
Cloud Billing puede usarse después para comparar el agregado de la revisión,
pero no ofrece una etiqueta fiable por llamada cuando hay concurrencia.

Si Twilio devuelve HTTP 404 para un SID antiguo (por cuenta distinta o recurso
eliminado), se conserva la duración local y se marca `last_error =
twilio_call_not_found`; se elimina de la cola de reintentos y no se presenta
un coste Twilio cero como si fuera real.
Tras corregir cuenta, región o credenciales, esos registros se pueden reabrir
una sola vez con `python scripts/reconcile_call_economics.py
--requeue-twilio-not-found --limit 200`.

Los estados son `pending`, `partial`, `provisional`, `final` y `error`; los
fallos transitorios quedan en `last_error`/logs y son reintentables.

## Reparar resúmenes existentes

La metodología `call-economics-v3` valora Gemini desde los incrementos ya
normalizados de `call_ai_usage_events`, tanto al cerrar la llamada como en la
conciliación. No vuelve a calcular deltas desde `raw_usage`. Las líneas Gemini
se actualizan por métrica/modelo/región, incluyendo claves históricas, para no
duplicar costes cuando cambie una versión de tarifa. Se mantiene la atribución
histórica de Cloud Run. Las consultas de importes ejecutan `flush()` dentro de
la transacción porque las sesiones tienen `autoflush=False`.

La reparación procesa exclusivamente `RESTAURANT_ID`, llamadas finalizadas y
como máximo 200 por lote. Incluye los resúmenes existentes y crea los ausentes.
No consulta Twilio ni realiza llamadas Live. Usa el catálogo y FX históricos
guardados; un dato que falte queda parcial, nunca se estima consumo Gemini.

```powershell
python scripts/repair_call_economics.py --limit 200 --batch-id UUID
python scripts/repair_call_economics.py --apply --limit 200 --batch-id UUID
```

Sin `--apply`, todas las escrituras se revierten y se imprime la comparación.
Para continuar, pasar `--after-call-id` con el cursor del lote anterior hasta
obtener menos de 200 registros. Repetir la aplicación conserva los mismos
componentes e importes. Antes de una reparación completa se pausan las tres
programaciones y se espera a que finalicen sus ejecuciones; después se valida
que los resúmenes coincidan con el ledger y se reanudan. Cada llamada modificada
guarda en `audit_metadata.economic_repairs` el lote, origen, instantánea anterior
y posterior en la misma transacción. Estas instantáneas permiten restaurar las
líneas/resumen afectados si hiciera falta revertir la operación; no modificar
eventos de consumo ni tablas de tarifas durante la reparación.

`audit_metadata.incomplete_reasons` separa tarifas, FX y precios Twilio pendientes
de consumo/modalidades ausentes y SIDs inaccesibles. Los primeros conservan
backoff; los segundos quedan parciales terminales cuando no hay otra dependencia
recuperable. Un 404 histórico no se reabre automáticamente. `final` requiere
precios Twilio definitivos (incluidos hijos y mensajes vinculados), consumo
desglosado y valorado, y conversión disponible. Sigue siendo un ledger bruto
operativo: `allocated_estimate` no pasa a ser una factura exacta de Cloud Run.

Los eventos JSON `call_economics_reconciled`, `call_economics_reconcile_failed`,
`call_economics_repair` y `call_economics_job` contienen restaurante, llamada,
estado, intentos, siguiente ejecución y motivos. El evento del Job incluye
contadores y backlog por estado/motivo; una ejecución exitosa con `claimed=0`
no significa que todas las llamadas tengan coste completo. Estos logs no
incluyen credenciales, teléfonos ni conversaciones.
