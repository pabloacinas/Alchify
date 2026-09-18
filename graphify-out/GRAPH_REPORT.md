# Graph Report - AlchifyBackend  (2026-09-18)

## Corpus Check
- 193 files · ~94,880 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: (none) 3, .ini 2, .example 1)

## Summary
- 2054 nodes · 5620 edges · 122 communities (88 shown, 34 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 449 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Postgres Repository
- Gestor Reservas
- Gestionar Media Live
- Consulta Pura Para Canales Conversacionales
- Get User Context
- Errors Py
- Test Live Turn Orchestrator
- Gemini Live Session
- Boolean
- Dispose Engine
- Runtime Py
- Alchify Reservations Init
- Disponibilidad Py
- Dependencies Py
- Call Economics
- Audio Py
- Live Turn Orchestrator
- Fake Reservations
- Alchify Database Init
- Management Service
- Config Py
- Alchify
- Alchify Restaurant Init
- Stable Connection Id
- Ejecutar Herramienta Live
- Exception
- Evidence Py
- Security Py
- Chat Py
- Message Delivery
- Reserva
- Alchify Messaging
- Service Py
- Controlador Telefonia Live
- Skipif
- Test Whatsapp Chatbot Py
- Twilio Status Callback Url
- Get Db Session
- Local Audio Py
- Concurrent Futures
- Internal Py
- Validators Py
- Ubicaciones Py
- Normalizar Ubicacion
- Alchify Economics Init
- Alchify Telephony Live Controladortelefonialive Bloquear
- Correction After Tool Failure
- Auxiliar Para Obtener Una Fecha
- Economics Py
- Completa Una Consulta Parcial Y
- Conftest Py
- Alchify Database
- Skip Unless
- Fixture
- Solicitudes Py
- Sms Py
- Live To Twilio Audio
- Billing Plans And Usage Py
- Billing Py
- Normalization Py
- Llamada
- Detalle Cierre Live
- Devuelve Una Instrucci N Breve
- Service Py
- Economics Service
- Chat Py
- Test Live Chatbot Prompt Py
- Manager Py
- Greeting Period
- Alchify Whatsapp Chatbot Init
- Alembic
- Database Url
- Push Py
- Transfer Py
- Allow Whatsapp Datetime
- Router Py
- Es Silencio Mulaw
- Google Genai
- Alchify Telephony
- Call History Metrics
- Microfono Stream
- Allow Live Availability
- Atribuye El Tiempo De Un
- Correct Ecb Fx Convention Py
- Test Live Reservas Py
- Alchi Burger Tenant Configuration
- Multi Restaurant Py
- Local Runtime Stack
- Alchify Voice Init
- Acorta Sin Dejar Una Palabra
- Test Comando Cancelar Con Codigo
- Test Rate Limit Corta Antes
- Asynchronous Cost Reconciliation
- Alchify Api Init
- Alchify Auth Init
- Alchify Billing Init
- Alchify Core Init
- Alchify Init
- Versioned Pricing Catalog
- Gemini Live Greeting Prewarm
- Script System Prompt Example
- Tests Guion Pruebas E2e
- Tests Guion Pruebas E2e

## God Nodes (most connected - your core abstractions)
1. `Config` - 200 edges
2. `WhatsAppChatbotService` - 102 edges
3. `PostgresRepository` - 82 edges
4. `get_db_session()` - 80 edges
5. `FakeReservations` - 80 edges
6. `get_restaurant_config()` - 77 edges
7. `ManagementService` - 66 edges
8. `ControladorTelefoniaLive` - 61 edges
9. `_interpretation()` - 61 edges
10. `GestorReservas` - 58 edges

## Surprising Connections (you probably didn't know these)
- `test_webhook_delega_en_chatbot_y_envia_su_respuesta()` --uses--> `Config`  [INFERRED]
  tests/test_whatsapp_chatbot_webhook.py → alchify/config.py
- `test_webhook_desactivado_no_procesa_ni_responde_a_cancelar()` --uses--> `Config`  [INFERRED]
  tests/test_whatsapp_chatbot_webhook.py → alchify/config.py
- `test_webhook_no_reenvia_la_respuesta_de_un_messagesid_duplicado()` --uses--> `Config`  [INFERRED]
  tests/test_whatsapp_chatbot_webhook.py → alchify/config.py
- `test_reserva_sigue_vigente_durante_su_duracion()` --uses--> `PostgresRepository`  [INFERRED]
  tests/test_whatsapp_chatbot.py → alchify/database/repository.py
- `main()` --uses--> `Config`  [INFERRED]
  scripts/backfill_call_economics.py → alchify/config.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Multi-restaurant Cloud Run tenancy pattern** — readme_backend_architecture, alchify_caprichos_oviedo_tenant_configuration, alchify_caprichos_salinas_tenant_configuration [INFERRED 0.95]
- **Local PostgreSQL bootstrap flow** — compose_postgres_service, compose_migration_service, compose_backend_service [EXTRACTED 1.00]
- **Call cost capture and reconciliation lifecycle** — docs_call_economics_auditable_call_economics, docs_call_economics_async_reconciliation, docs_call_economics_reconciliation_jobs [EXTRACTED 1.00]

## Communities (122 total, 34 thin omitted)

### Community 0 - "Postgres Repository"
Cohesion: 0.10
Nodes (15): PostgresRepository, Any, datetime, Busca reservas vigentes combinando los identificadores aportados. El teléfono…, Acepta o rechaza una solicitud basic sin comprobar disponibilidad., Finaliza reservas confirmadas cuya duración completa ya ha pasado. La…, Consulta disponibilidad sin bloquear mesas., Repositorio concreto de reservas para PostgreSQL. (+7 more)

### Community 1 - "Gestor Reservas"
Cohesion: 0.08
Nodes (17): GestorReservas, _aplicar_hora(), normalizar_hora_restaurante(), _locations(), Valida si una hora está dentro de los turnos configurados de comida o cena., Comprueba si el restaurante está abierto ese día., Genera un mensaje descriptivo sobre los datos que el usuario ha corregido., _configurar_mesas() (+9 more)

### Community 2 - "Gestionar Media Live"
Cohesion: 0.06
Nodes (17): gestionar_media_live(), _CallConsoleFilter, _CallLogBufferHandler, close_call_logger(), get_call_logger(), obtener_log_crudo(), Formatea cada registro en la zona local del restaurante., Conserva el mismo texto formateado que se muestra en la terminal. (+9 more)

### Community 3 - "Consulta Pura Para Canales Conversacionales"
Cohesion: 0.08
Nodes (28): Consulta pura para canales conversacionales. El repositorio ya filtra las…, _affirmative(), ChatbotResult, _clean_text(), _codigo_cancelacion_rapida(), _codigo_en(), _greeting(), _interpretation_empty() (+20 more)

### Community 4 - "Get User Context"
Cohesion: 0.08
Nodes (33): get_user_context(), Contexto de autorización futuro, deliberadamente sin autenticación V1., UserContext, me(), get_configuration(), list_notifications(), mark_all_read(), mark_read() (+25 more)

### Community 5 - "Errors Py"
Cohesion: 0.09
Nodes (40): authentication_error_handler(), database_error_handler(), domain_error_handler(), error_body(), ErrorResponse, _is_api_request(), Any, BaseModel (+32 more)

### Community 7 - "Gemini Live Session"
Cohesion: 0.08
Nodes (7): GeminiLiveSession, Traduce mensajes del SDK a eventos simples del dominio de voz., Evita una locución previa cuando un turno de reserva invoca tools. Sólo se…, Descarta una generación no fiable y solicita una locución segura., Abre una sesión nueva o reanuda la última sesión conocida., Envía un iterador asíncrono de PCM16 a la sesión abierta., TestGeminiLiveSession

### Community 8 - "Boolean"
Cohesion: 0.07
Nodes (24): _boolean(), LiveCallManager, PendingLiveCall, Ciclo de vida de sesiones Live iniciadas antes del Media Stream de Twilio., Prewarms independientes, indexados por CallSid y con TTL defensivo., asyncio, main(), Client (+16 more)

### Community 9 - "Dispose Engine"
Cohesion: 0.08
Nodes (36): dispose_engine(), Cierre ordenado del pool de conexiones. Debe llamarse al apagar la aplicación., alchify_restaurant, _comprobar_base_de_datos(), _formulario_twilio_validado(), health_ready(), _host_publico(), lifespan() (+28 more)

### Community 10 - "Runtime Py"
Cohesion: 0.11
Nodes (33): BillingMeterService, BillingUsageService, MeterResolution, datetime, Decimal, Resolución de contadores y medición idempotente del consumo real., Resuelve el contador comercial activo, sin autorizar servicios. La…, Inserta un único evento por hecho de proveedor, respetando el pool histórico. (+25 more)

### Community 11 - "Alchify Reservations Init"
Cohesion: 0.08
Nodes (9): __getattr__(), Gestión conversacional, validación y persistencia de reservas. Los imports son…, Fachada de operaciones de reserva compartida por todos los canales., Cierra las reservas cuya duración completa ya ha pasado. Se ejecuta antes de…, ServicioReservasReal, test_basic_creation_uses_pending_request_repository_without_availability(), test_basic_request_listing_allows_operational_default_range(), test_complete_creation_keeps_existing_repository_path() (+1 more)

### Community 12 - "Disponibilidad Py"
Cohesion: 0.12
Nodes (26): DisponibilidadMesasRespuesta, DisponibilidadRespuesta, MesaDisponibilidad, BaseModel, Schemas del endpoint de disponibilidad., ReservaConflictiva, Modelos Pydantic del contrato HTTP V1., APIModel (+18 more)

### Community 13 - "Dependencies Py"
Cohesion: 0.10
Nodes (28): get_management_service(), Dependencias HTTP. La identidad se deja como interfaz para el Hito E. En V1 no…, Crea el adaptador de casos de uso para una petición HTTP., require_basic_mode(), require_complete_mode(), cancelar_reserva(), crear_reserva(), finalizar_reserva() (+20 more)

### Community 14 - "Call Economics"
Cohesion: 0.10
Nodes (31): CallEconomics, FxRate, Resumen contable derivado de una llamada. Los importes del resumen están…, Tipo de cambio diario usado para la moneda de reporte., alchify_economics, _add_twilio_component(), _decimal(), _has_missing_reporting_amount() (+23 more)

### Community 15 - "Audio Py"
Cohesion: 0.10
Nodes (22): crear_blob_pcm(), iterar_frames_pcm(), Contratos de audio PCM usados por Gemini Live., Devuelve el tamaño exacto de un frame PCM16 para la duración indicada., Divide PCM16 en frames conservando opcionalmente el último frame parcial., Crea el blob PCM16 con el MIME type exigido por Gemini Live., tamano_frame_pcm(), Integración de voz nativa con Gemini Live. (+14 more)

### Community 16 - "Live Turn Orchestrator"
Cohesion: 0.10
Nodes (8): LiveTurnOrchestrator, Ejecuta las herramientas nativas de Gemini Live de forma segura., Protege cualquier respuesta a una propuesta ya presentada. Si el modelo intenta…, Marca que el modelo terminó una locución posterior a la propuesta., Impide que un valor inventado por el modelo alcance disponibilidad., Procesa una llamada exactamente una vez por identificador de Gemini., Convierte una FunctionCall del SDK en su FunctionResponse correlacionada., _telefono_para_voz()

### Community 17 - "Fake Reservations"
Cohesion: 0.10
Nodes (26): FakeReservations, _interpretation(), _prepare_agent_create(), test_agente_confirma_en_turno_posterior_y_conserva_operacion_determinista(), test_agente_correccion_de_ubicacion_bloquea_confirmacion_del_mismo_turno(), test_agente_prepara_sin_escribir_y_exige_turno_posterior(), test_cambio_de_disponibilidad_no_crea_y_conserva_los_datos(), test_cancelacion_natural_exige_confirmacion_y_conserva_version() (+18 more)

### Community 18 - "Alchify Database Init"
Cohesion: 0.16
Nodes (26): Persistencia del asistente., AppUser, Mesa, NotificationRead, PricingCatalog, PushSettings, Cuenta operativa del restaurante., Catálogo versionado de tarifas publicadas o reconciliadas. (+18 more)

### Community 19 - "Management Service"
Cohesion: 0.17
Nodes (5): ManagementService, Any, date, datetime, Adaptador sin estado entre la API HTTP y la fachada de reservas.

### Community 20 - "Config Py"
Cohesion: 0.11
Nodes (20): Configuración central del backend. En Cloud Run todos los valores llegan…, alchify_reservations, Servicios de persistencia y operaciones de reserva., Logger por llamada con copia textual para persistir en PostgreSQL., Selección determinista y segura de reservas del cliente., Run migrations in 'offline' mode. This configures the context with just a URL…, Run migrations in 'online' mode. In this scenario we need to create an Engine…, run_migrations_offline() (+12 more)

### Community 21 - "Alchify"
Cohesion: 0.11
Nodes (20): alchify, Config, Parámetros del sistema, tipados y configurables por entorno., Impide publicar una revisión productiva con valores locales o incompletos., listens_for, Fija el tenant para los defaults PostgreSQL de identificadores locales., _set_restaurant_context(), _default_restaurant_id() (+12 more)

### Community 22 - "Alchify Restaurant Init"
Cohesion: 0.17
Nodes (26): Configuración externa y tipada del restaurante activo., configure_restaurant(), _download_from_gcs(), _greeting_path_for_voice(), initialize_restaurant_config(), load_restaurant_config(), Carga coherente de la configuración de un restaurante desde BD y Storage., Devuelve el saludo específico de voz sin alterar recursos no estándar. La base… (+18 more)

### Community 23 - "Stable Connection Id"
Cohesion: 0.11
Nodes (17): stable_connection_id(), Controlador asíncrono de Twilio Media Streams para Gemini Live., AudioTurnState, StrEnum, Estados explícitos del turno de audio de una llamada Live., crear_configuracion_live(), obtener_cliente_live(), Cliente y configuración de sesión para Vertex AI Gemini Live. (+9 more)

### Community 24 - "Ejecutar Herramienta Live"
Cohesion: 0.13
Nodes (10): ejecutar_herramienta_live(), Ejecuta la herramienta sobre el contexto o servicio de reservas recibido.…, Devuelve el día de la semana canónico de una fecha ISO válida., Acepta el contexto Live, el gestor legado o el servicio directamente., _reservation_service(), _weekday_for_iso_date(), object, patch (+2 more)

### Community 25 - "Exception"
Cohesion: 0.10
Nodes (17): Exception, Ejecuta un turno. Un error del proveedor no puede causar un write., Bucle acotado de tool calling para un único turno de WhatsApp., Aísla un fallo de tool y revierte sólo sus cambios parciales., Devuelve el cliente normal o uno efímero con deadline de recuperación., Extrae el estado HTTP sin acoplarse a una versión del SDK de Google., Reintenta una sola vez fallos transitorios sin agotar el webhook., WhatsAppConversationAgent (+9 more)

### Community 26 - "Evidence Py"
Cohesion: 0.11
Nodes (22): classify_confirmation(), mentioned_hours(), normalize_intent_text(), Interpretación conservadora de evidencia aportada por el cliente., Clasifica una confirmación sin convertir una duda en autorización., Detecta ninguna, una o varias horas sin duplicar fragmentos HH:MM., _afirmacion_breve(), _anotar_horas_para_voz() (+14 more)

### Community 27 - "Security Py"
Cohesion: 0.16
Nodes (15): create_access_token(), create_refresh_token(), decode_access_token(), hash_password(), hash_refresh_token(), Primitivas criptográficas para credenciales y sesiones., verify_password(), AuthService (+7 more)

### Community 28 - "Chat Py"
Cohesion: 0.17
Nodes (18): chatear(), procesar_turno(), Flujo de conversación de texto compartido por los puntos de entrada., Genera los chunks de respuesta y actualiza el historial al finalizar., Ejecuta el modo texto interactivo., cargar_contexto_restaurante(), Acceso al contexto externo ya validado durante el arranque., crear_system_prompt() (+10 more)

### Community 29 - "Message Delivery"
Cohesion: 0.16
Nodes (21): MessageDelivery, NotificationEvent, PushDelivery, PushSubscription, Outbox transaccional de comprobantes SMS/WhatsApp para reservas de voz., Persistencia y asignación atómica de mesas en PostgreSQL. El repositorio expone…, itertools, secrets (+13 more)

### Community 30 - "Reserva"
Cohesion: 0.19
Nodes (22): Reserva, ReservaMesa, dejar_una_mesa(), futuro(), parametrize, test_codigo_generado_tiene_seis_digitos_y_telefono_se_normaliza(), test_concurrencia_10_conexiones_independientes_y_sin_huerfanas(), intentar() (+14 more)

### Community 31 - "Alchify Messaging"
Cohesion: 0.14
Nodes (22): alchify_messaging, canal_configurado(), _canal_habilitado(), canal_para_cliente(), enviar_cancelacion_async(), enviar_comprobante_reserva_async(), _enviar_con_fallback(), _modulo() (+14 more)

### Community 32 - "Service Py"
Cohesion: 0.14
Nodes (18): add_months(), BillingOverviewService, current_cycle(), _decimal(), _number(), date, datetime, Cálculo de ciclos y consumo visual del acuerdo operativo. (+10 more)

### Community 33 - "Controlador Telefonia Live"
Cohesion: 0.14
Nodes (6): ControladorTelefoniaLive, Entrega a Twilio la misma sesión Live preparada durante el ringing., Activa la captura económica una vez existe la fila de llamada., Envía la despedida sin arrastrar silencio terminal de Gemini., Programa la reapertura del micrófono al terminar el audio audible., Controlador que puentea el audio en streaming entre Twilio Voice y Gemini Live.

### Community 34 - "Skipif"
Cohesion: 0.11
Nodes (13): skipif, fixture, Live expone un flujo de dos pasos para no mutar sin confirmación., Fallo esperado: No valida si personas <= 0., Verifica que las nuevas herramientas implementadas funcionan correctamente…, Conecta con Gemini Live en Vertex AI para validar su comportamiento en vivo…, Fallo esperado: Actualmente el modo live permite comprobar y da por disponible…, Validar que crear_reserva no permita reservas los Lunes/Martes. (+5 more)

### Community 35 - "Test Whatsapp Chatbot Py"
Cohesion: 0.15
Nodes (22): Una orden nueva no puede quedar secuestrada por collect_create., _reservation(), test_busqueda_whatsapp_filtra_nombre_sin_tildes_dentro_del_remitente(), test_codigo_ajeno_al_telefono_no_se_puede_gestionar(), test_comprobante_fija_el_objetivo_ante_referencias_alucinadas(), test_consulta_selecciona_una_reserva_y_la_reutiliza(), test_datos_nuevos_no_cambian_la_reserva_seleccionada_durante_modificacion(), test_elegir_campo_pide_el_valor_y_no_repite_la_pregunta() (+14 more)

### Community 36 - "Twilio Status Callback Url"
Cohesion: 0.19
Nodes (21): twilio_status_callback_url(), _construir_comprobante_reserva(), _construir_mensaje_cancelada(), _content_sid_comprobante(), _enviar(), enviar_cancelacion_async(), enviar_comprobante_reserva_async(), _normalizar_telefono() (+13 more)

### Community 37 - "Get Db Session"
Cohesion: 0.15
Nodes (14): get_db_session(), Factoría de sesiones/transacciones con context manager. Garantiza el rollback…, datetime, Lee el estado tras una colisión sin volver a consumir cupo., Consume el cupo bajo bloqueo; nunca deja que el modelo lo evite., Adaptador SQLAlchemy para el estado JSON persistido del chatbot., Vincula un comprobante enviado con la siguiente conversación. Un comprobante es…, Deduplica y reserva el cupo antes de que se invoque al modelo. (+6 more)

### Community 38 - "Local Audio Py"
Cohesion: 0.10
Nodes (11): calcular_rms(), Captura de micrófono y reproducción de PCM mediante sounddevice., Marca cancelación y vacía la cola pendiente (barge-in)., Bloquea hasta que la cola esté vacía., RMS aproximado para detectar voz durante reproducción (barge-in heurístico)., Reproductor en hilo: consume bytes LINEAR16 mono a 24 kHz de Live., ReproductorPCM, numpy (+3 more)

### Community 39 - "Concurrent Futures"
Cohesion: 0.14
Nodes (16): concurrent_futures, client(), _fecha_hora_abierta(), fixture, Pruebas de integración de la API V1 contra PostgreSQL real., test_alta_concurrente_http_devuelve_un_409(), test_api_crud_es_atomico_idempotente_y_con_aviso_fallido(), test_asignacion_manual_permite_deficit_y_bloquea_solapes() (+8 more)

### Community 40 - "Internal Py"
Cohesion: 0.15
Nodes (18): dispatch_notifications(), post, Endpoint privado para Cloud Scheduler o ejecución operativa de la cola., reconcile_economics(), DispatchResult, MarkAllResult, NotificationCount, NotificationItem (+10 more)

### Community 41 - "Validators Py"
Cohesion: 0.15
Nodes (15): _ahora_restaurante(), fecha_es_abierta(), hora_en_horario_cocina(), minutos_desde_hora(), datetime, Validadores puros compartidos por reservas conversacionales y Gemini Live., Valida una hora canónica sin reinterpretar una meridiana explícita., Devuelve la hora actual en la zona del restaurante. Los procesos Docker usan… (+7 more)

### Community 42 - "Ubicaciones Py"
Cohesion: 0.17
Nodes (18): actualizar_mesa(), crear_mesa(), delete, patch, post, Rutas de inventario configurado del restaurante., retirar_mesa(), MesaInventarioResponse (+10 more)

### Community 43 - "Normalizar Ubicacion"
Cohesion: 0.18
Nodes (9): normalizar_ubicacion(), Acepta únicamente un nombre concreto, nunca un marcador del modelo., validar_nombre_titular(), validar_personas(), _iso(), _normalizar_telefono(), Flujos de reserva que requieren validación y confirmación explícita., Compatibilidad con dobles antiguos y evidencia AM/PM en producción. (+1 more)

### Community 44 - "Alchify Economics Init"
Cohesion: 0.16
Nodes (11): Medición y reconciliación de costes por llamada., CallEconomicsRecorder, Acumulador ligero usado por el loop Live. ``record_usage_message`` no hace I/O.…, Asocia de forma segura una captura iniciada durante el prewarm., Indica si cada observación con tokens trae un desglose facturable. El total…, test_normalize_usage_metadata_preserves_modalities_and_optional_counters(), test_recorder_deduplicates_and_deltas_cumulative_live_usage(), test_recorder_does_not_claim_pricing_complete_without_modality_details() (+3 more)

### Community 45 - "Alchify Telephony Live Controladortelefonialive Bloquear"
Cohesion: 0.16
Nodes (4): Descarta audio recibido fuera de la ventana de escucha., Pide una repetición si no comienza una respuesta tras abrir el micrófono., Interviene si hay señal de voz pero Gemini no obtiene texto., Cierra una intervención excesivamente larga sin perder lo entendido.

### Community 46 - "Correction After Tool Failure"
Cohesion: 0.12
Nodes (12): correction_after_tool_failure(), public_tool_payload(), Any, Oculta secretos operativos que Gemini no necesita verbalizar., Devuelve la instrucción correctiva solo para un resultado estructurado. Los…, _invocar(), Adaptador asíncrono sobre una sesión del SDK de Gemini Live., Procesa un mensaje del servidor respetando interrupciones y tool calls. (+4 more)

### Community 48 - "Economics Py"
Cohesion: 0.19
Nodes (16): _component(), get_call_economics(), get_economics_summary(), _money(), datetime, Decimal, Consulta autenticada del ledger económico de llamadas., CallEconomicsResponse (+8 more)

### Community 49 - "Completa Una Consulta Parcial Y"
Cohesion: 0.15
Nodes (9): Completa una consulta parcial y reutiliza el motor determinista de Live., WhatsAppChatbotService, test_confirmacion_natural_no_limitada_a_una_lista_de_palabras(), test_errores_internos_de_dominio_no_llegan_al_cliente(), test_interpretacion_confirm_sin_propuesta_no_muta(), test_interprete_vertex_no_propaga_json_invalido_despues_del_reintento(), test_interprete_vertex_reintenta_si_la_respuesta_json_llega_truncada(), test_rechazar_propuesta_no_modifica_la_reserva() (+1 more)

### Community 50 - "Conftest Py"
Cohesion: 0.18
Nodes (16): _assert_test_database(), bloquear_envios_externos_en_pruebas(), _bootstrap_manifest(), configurar_restaurante_runtime_de_prueba(), db_engine(), db_session(), fresh_installation(), postgres_connection() (+8 more)

### Community 51 - "Alchify Database"
Cohesion: 0.21
Nodes (12): alchify_database, Estado efímero del chatbot, aislado por restaurante y teléfono., WhatsAppChatSession, Compatibilidad para crear el primer usuario de un restaurante ya dado de alta.…, Casos de uso del centro de notificaciones compartido por cuenta., Fachada pública del chatbot de WhatsApp., Persistencia de sesiones de WhatsApp y control de concurrencia., contextlib (+4 more)

### Community 52 - "Skip Unless"
Cohesion: 0.23
Nodes (3): skipUnless, fixture, TestIntegracion

### Community 53 - "Fixture"
Cohesion: 0.15
Nodes (3): fixture, patch, TestReservasUnitarias

### Community 54 - "Solicitudes Py"
Cohesion: 0.17
Nodes (12): aceptar_solicitud(), actualizar_solicitud(), listar_ubicaciones_basic(), obtener_solicitud(), patch, post, Bandeja operativa del modo basic., rechazar_solicitud() (+4 more)

### Community 55 - "Sms Py"
Cohesion: 0.22
Nodes (14): _construir_comprobante_reserva(), _construir_mensaje_cancelada(), _enviar(), enviar_cancelacion_async(), enviar_comprobante_reserva_async(), _normalizar_telefono(), _quitar_acentos(), Envío de SMS de confirmación de reserva vía Twilio (asíncrono). (+6 more)

### Community 56 - "Live To Twilio Audio"
Cohesion: 0.17
Nodes (5): LiveToTwilioAudio, Convierte PCM16 24 kHz de Live a frames mu-law 8 kHz de Twilio., Convierte streaming mu-law 8 kHz de Twilio a PCM16 16 kHz para Live., TwilioToLiveAudio, TestTelefoniaLiveAudio

### Community 58 - "Billing Py"
Cohesion: 0.22
Nodes (13): obtener_consumo(), obtener_plan(), Lectura del plan comercial y del consumo acumulado., BillingConsumptionResponse, BillingMember, BillingMemberUsage, BillingMeterResponse, BillingPlanComponentResponse (+5 more)

### Community 59 - "Normalization Py"
Cohesion: 0.20
Nodes (11): nombre_coincide(), normalizar_nombre_busqueda(), Normalización segura de identificadores humanos usados en búsquedas., Compara nombres sin depender de tildes, caja o separadores. No aplica…, accessibility_correction(), _normalize(), Guardrails para hechos del restaurante que no pueden inferirse., Bloquea afirmaciones de accesibilidad sin evidencia documental. (+3 more)

### Community 60 - "Llamada"
Cohesion: 0.18
Nodes (8): Llamada, Sesión de una llamada y sus métricas agregadas., ConversationAuditService, datetime, Persistencia del historial estructurado de llamadas. Este módulo no escribe…, Repositorio de escritura para sesiones y transcripciones de llamadas., Consulta el estado persistido de una llamada por su CallSid de Twilio. La usa…, Asocia la llamada a una reserva y conserva su código, si existe.

### Community 61 - "Detalle Cierre Live"
Cohesion: 0.16
Nodes (8): _detalle_cierre_live(), _es_cierre_live_recuperable(), Extrae código y motivo de errores WebSocket sin depender del SDK., base64, cryptography_hazmat_primitives_asymmetric, cryptography_hazmat_primitives_serialization, Genera un par VAPID URL-safe para copiarlo al gestor de secretos., TestTelefoniaLiveLogging

### Community 62 - "Devuelve Una Instrucci N Breve"
Cohesion: 0.23
Nodes (11): Devuelve una instrucción breve al final del prompt telefónico si procede., recordatorio_estilo_live(), build_live_system_instruction(), _caller_phone_context(), _completion_channel_rule(), Construcción del prompt específico del canal telefónico Live. Las reglas…, Compone una única instrucción para Gemini Live, ordenada por prioridad., _service_mode_rule() (+3 more)

### Community 63 - "Service Py"
Cohesion: 0.32
Nodes (10): _dump(), _int(), _modality(), _modality_counts(), normalize_usage_message(), Any, Ledger económico por llamada. La captura se mantiene deliberadamente…, Normaliza ``LiveServerMessage.usage_metadata`` sin asumir nombres viejos. (+2 more)

### Community 64 - "Economics Service"
Cohesion: 0.32
Nodes (8): EconomicsService, _fx(), _pricing_row(), datetime, Decimal, Persistencia y cálculo del resumen, segura frente a fallos secundarios., Guarda uso bruto y recalcula componentes conocidos en una transacción., _round_money()

### Community 65 - "Chat Py"
Cohesion: 0.22
Nodes (9): _build_generation_config(), convertir_mensajes_a_prompt(), generar_respuesta(), generar_respuesta_stream(), Clientes y utilidades de chat para modelos de lenguaje., Agente conversacional de WhatsApp con herramientas deterministas. Gemini…, copy, google (+1 more)

### Community 66 - "Test Live Chatbot Prompt Py"
Cohesion: 0.23
Nodes (8): _crear_controlador(), test_accesibilidad_sin_fuente_debe_escalar_al_equipo(), test_comprobante_se_comunica_en_futuro_y_sin_frase_fija(), test_confirmacion_final_no_debe_pronunciar_codigo(), test_despedida_anuncia_gestion_por_whatsapp_solo_con_chatbot(), test_despedida_no_anuncia_chatbot_cuando_esta_desactivado(), test_prompt_prohibe_formato_24_horas_tambien_fuera_de_herramientas(), test_regla_de_accesibilidad_tambien_es_invariante_del_prompt_general()

### Community 67 - "Manager Py"
Cohesion: 0.33
Nodes (9): closed_days_text(), _contains(), is_open_day(), is_service_open(), periods_for(), date, Reglas horarias estructuradas del restaurante activo., string (+1 more)

### Community 68 - "Greeting Period"
Cohesion: 0.22
Nodes (10): _greeting_period(), datetime, Devuelve la carpeta de saludo correspondiente a la hora local real., cargar_saludo_mulaw(), Adaptador de audio entre Twilio Media Streams y Gemini Live. Twilio envía y…, Divide bytes mu-law en frames de tamaño fijo (20 ms por defecto). El último…, Carga el audio pregrabado del saludo inicial, lo convierte a mu-law 8kHz y…, trocear_frames() (+2 more)

### Community 69 - "Alchify Whatsapp Chatbot Init"
Cohesion: 0.22
Nodes (9): Subsistema conversacional de WhatsApp., create_whatsapp_chatbot_router(), send(), whatsapp_reply(), Request, Router HTTP que adapta los webhooks de Twilio al chatbot., APIRouter, collections_abc (+1 more)

### Community 70 - "Alembic"
Cohesion: 0.18
Nodes (3): alembic, Keep tenant FKs and application filters, but remove PostgreSQL RLS., upgrade()

### Community 71 - "Database Url"
Cohesion: 0.20
Nodes (10): _database_url(), _integer(), Lee primero el entorno y usa el archivo local solo como compatibilidad., Lee la duración operativa, manteniendo la variable histórica en horas. La…, Construye una URL PostgreSQL local o por socket de Cloud SQL., _reservation_duration_override_minutes(), _setting(), test_construye_database_url_para_socket_cloud_sql() (+2 more)

### Community 72 - "Push Py"
Cohesion: 0.33
Nodes (9): check_expo_receipts(), _payload(), PushResult, Adaptadores Web Push y Expo Push sin estado., Consulta receipts; Expo puede tardar, por lo que ausencias se conservan para…, _send_expo(), send_push(), _send_web() (+1 more)

### Community 73 - "Transfer Py"
Cohesion: 0.29
Nodes (5): construir_twiml_transferencia(), Transferencia de una llamada en curso a una persona real (Twilio Voice). Twilio…, Devuelve el TwiML que marca al número del camarero. Sin ``anuncio`` no se añade…, TestConstruirTwimlTransferencia, xml_sax_saxutils

### Community 74 - "Allow Whatsapp Datetime"
Cohesion: 0.20
Nodes (9): _allow_whatsapp_datetime(), Validador determinista que conserva la semántica AM/PM de producción., test_12_30_pm_sigue_siendo_12_30(), test_am_multiturno_no_se_reaplica(), test_cambiar_hora_pm_por_24h_sustituye_el_meridiem(), test_creacion_pm_en_un_mensaje_genera_22_15(), test_creacion_pm_multiturno_canoniza_y_descarta_meridiem(), test_hora_24h_no_hereda_pm_inferido_por_modelo() (+1 more)

### Community 75 - "Router Py"
Cohesion: 0.25
Nodes (6): Agregador de rutas HTTP versionadas., consultar_disponibilidad(), consultar_disponibilidad_mesas(), Rutas de consulta de disponibilidad., Routers de recursos de la API V1., FastAPI

### Community 77 - "Google Genai"
Cohesion: 0.33
Nodes (5): google_genai, Protecciones de confirmación y notificaciones para reservas por voz., types, unittest, unittest_mock

### Community 78 - "Alchify Telephony"
Cohesion: 0.25
Nodes (6): alchify_telephony, alchify_whatsapp_chatbot, FakeRepository, test_webhook_delega_en_chatbot_y_envia_su_respuesta(), test_webhook_desactivado_no_procesa_ni_responde_a_cancelar(), test_webhook_no_reenvia_la_respuesta_de_un_messagesid_duplicado()

### Community 79 - "Call History Metrics"
Cohesion: 0.25
Nodes (3): CallHistoryMetrics, Métricas de latencia calculadas durante una llamada., Cierra la atribución local de Cloud Run sin afectar al cierre de voz.

### Community 80 - "Microfono Stream"
Cohesion: 0.25
Nodes (3): MicrofonoStream, Captura mono int16 a 16 kHz; expone una cola de chunks bytes., Generador bloqueante de chunks PCM hasta que se cierre el stream.

### Community 81 - "Allow Live Availability"
Cohesion: 0.25
Nodes (8): _allow_live_availability(), test_completar_consulta_comprueba_disponibilidad_antes_de_pedir_nombre(), test_consulta_a_las_diez_sin_personas_pide_comensales_y_no_consulta(), test_consulta_disponibilidad_no_crea_propuesta(), test_consulta_seguida_de_peticion_explicita_continua_reserva(), test_disponibilidad_whatsapp_con_datos_faltantes_no_consulta_mesas(), test_disponibilidad_whatsapp_con_todos_los_datos_usa_motor_live(), test_reserva_posterior_reutiliza_disponibilidad_y_entonces_pide_nombre()

### Community 82 - "Atribuye El Tiempo De Un"
Cohesion: 0.38
Nodes (3): Atribuye el tiempo de un proceso entre llamadas concurrentes. Cloud Run factura…, RuntimeCallTracker, test_runtime_tracker_splits_overlapping_calls()

### Community 83 - "Correct Ecb Fx Convention Py"
Cohesion: 0.43
Nodes (6): downgrade(), Correct ECB quote convention used by call economics. Revision ID: 6b7c8d9e0f1a…, Recalcula los importes derivados sin tocar el ledger nativo., _refresh_component_eur_amounts(), _refresh_gross_summaries(), upgrade()

### Community 84 - "Test Live Reservas Py"
Cohesion: 0.71
Nodes (6): dia_semana(), _orchestrator(), proximo_dia_abierto(), test_comprobar_disponibilidad_guardrail(), test_comprobar_disponibilidad_rechaza_dia_y_fecha_contradictorios(), test_flujo_reserva_live_tool_calling()

### Community 85 - "Alchi Burger Tenant Configuration"
Cohesion: 0.40
Nodes (5): Alchi Burger tenant configuration, Caprichos Salinas tenant configuration, Multi-restaurant backend architecture, Configuration source separation, Runtime configuration snapshot

### Community 86 - "Multi Restaurant Py"
Cohesion: 0.60
Nodes (3): _drop_constraint_if_exists(), _drop_index_if_exists(), upgrade()

### Community 87 - "Local Runtime Stack"
Cohesion: 0.60
Nodes (5): Local backend service, Local Docker Compose stack, Alembic migration service, Local PostgreSQL service, PostgreSQL-only runtime persistence

### Community 88 - "Alchify Voice Init"
Cohesion: 0.50
Nodes (3): iniciar_bucle_voz_live(), Interacción de voz en tiempo real mediante Gemini Live., Carga el audio local sólo cuando se solicita el modo de terminal.

### Community 89 - "Acorta Sin Dejar Una Palabra"
Cohesion: 0.50
Nodes (3): Acorta sin dejar una palabra o elemento de lista partido., _truncate_response(), test_truncado_de_respuesta_no_corta_el_ultimo_elemento()

### Community 90 - "Test Comando Cancelar Con Codigo"
Cohesion: 0.50
Nodes (3): test_comando_cancelar_con_codigo_conserva_el_atajo_sin_vertex(), test_saludo_inicial_ofrece_crear_reserva_sin_invocar_vertex(), vertex_no_debe_ejecutarse()

### Community 107 - "Asynchronous Cost Reconciliation"
Cohesion: 0.67
Nodes (3): Asynchronous cost reconciliation, Auditable call economics, Per-restaurant reconciliation jobs

## Knowledge Gaps
- **11 isolated node(s):** `Configuration source separation`, `Alchi Burger tenant configuration`, `Caprichos Salinas tenant configuration`, `Auditable call economics`, `Versioned pricing catalog` (+6 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 600 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **34 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Config` connect `Alchify` to `Postgres Repository`, `Gestor Reservas`, `Gestionar Media Live`, `Consulta Pura Para Canales Conversacionales`, `Get User Context`, `Errors Py`, `Dispose Engine`, `Runtime Py`, `Alchify Reservations Init`, `Dependencies Py`, `Call Economics`, `Audio Py`, `Alchify Database Init`, `Management Service`, `Config Py`, `Alchify Restaurant Init`, `Stable Connection Id`, `Ejecutar Herramienta Live`, `Exception`, `Security Py`, `Chat Py`, `Message Delivery`, `Reserva`, `Alchify Messaging`, `Controlador Telefonia Live`, `Skipif`, `Twilio Status Callback Url`, `Get Db Session`, `Local Audio Py`, `Internal Py`, `Validators Py`, `Normalizar Ubicacion`, `Completa Una Consulta Parcial Y`, `Conftest Py`, `Alchify Database`, `Skip Unless`, `Fixture`, `Sms Py`, `Live To Twilio Audio`, `Llamada`, `Devuelve Una Instrucci N Breve`, `Service Py`, `Economics Service`, `Chat Py`, `Test Live Chatbot Prompt Py`, `Manager Py`, `Greeting Period`, `Alchify Whatsapp Chatbot Init`, `Push Py`, `Transfer Py`, `Google Genai`, `Alchify Telephony`, `Microfono Stream`, `Test Live Reservas Py`?**
  _High betweenness centrality (0.346) - this node is a cross-community bridge._
- **Why does `LiveTurnOrchestrator` connect `Live Turn Orchestrator` to `Controlador Telefonia Live`, `Skipif`, `Test Live Turn Orchestrator`, `Alchify Reservations Init`, `Google Genai`, `Audio Py`, `Config Py`, `Test Live Reservas Py`, `Stable Connection Id`, `Evidence Py`?**
  _High betweenness centrality (0.097) - this node is a cross-community bridge._
- **Why does `PostgresRepository` connect `Postgres Repository` to `Test Whatsapp Chatbot Py`, `Validators Py`, `Alchify Reservations Init`, `Completa Una Consulta Parcial Y`, `Alchify Database Init`, `Alchify Database`, `Config Py`, `Alchify`, `Conftest Py`, `Acorta Sin Dejar Una Palabra`, `Chat Py`, `Message Delivery`, `Reserva`?**
  _High betweenness centrality (0.085) - this node is a cross-community bridge._
- **Are the 131 inferred relationships involving `Config` (e.g. with `get_user_context()` and `require_basic_mode()`) actually correct?**
  _`Config` has 131 INFERRED edges - model-reasoned connections that need verification._
- **Are the 6 inferred relationships involving `WhatsAppChatbotService` (e.g. with `Config` and `WhatsAppChatSession`) actually correct?**
  _`WhatsAppChatbotService` has 6 INFERRED edges - model-reasoned connections that need verification._
- **Are the 18 inferred relationships involving `PostgresRepository` (e.g. with `Config` and `Mesa`) actually correct?**
  _`PostgresRepository` has 18 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Configuration source separation`, `Alchi Burger tenant configuration`, `Caprichos Salinas tenant configuration` to the rest of the system?**
  _11 weakly-connected nodes found - possible documentation gaps or missing edges._