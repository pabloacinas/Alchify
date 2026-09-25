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
`alchify-economics-reconcile`,
`alchify-economics-reconcile-caprichos-oviedo` y
`alchify-economics-reconcile-caprichos-salinas` (con sus jobs `-5m`). Cada
uno usa solo las credenciales Twilio del servicio correspondiente y se ejecuta
cada cinco minutos. Así no se añade latencia al servicio de voz ni se expone un
endpoint de reconciliación a Internet. Manualmente se puede ejecutar
`python scripts/reconcile_call_economics.py --limit 200` con las mismas
variables de entorno del servicio. El workflow de despliegue sincroniza la
imagen y las variables del servicio con su Job económico y comprueba que
coincidan. Los cambios de variables hechos desde el administrador también
sincronizan el Job; si aparece un aviso de fallo en ese paso, las llamadas no
se reconciliarán hasta corregir la configuración del Job.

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
