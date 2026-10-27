# AlchifyVideoStudio — plan técnico de implementación

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.
> `AlchifyVideoStudio/` no está incluido en este checkout; el plan no acredita su implementación disponible aquí.

Fecha de verificación: 15 de septiembre de 2026.

## Actualización de capacidades Vertex — 15 de septiembre de 2026

La configuración implementada sustituye la voz heredada `es-ES-Standard-A` por `gemini-3.1-flash-tts-preview` en Vertex AI, con `Kore` como voz base y `es-ES`. El modelo se selecciona en el registry, no en la orquestación. La dirección de voz contiene voz, estilo, tono/emoción, ritmo, acento y etiquetas; el adaptador aplica solo los controles declarados por el modelo.

El registry separa `first_frame`, `last_frame`, `subject_reference_images` y `reference_images`. Los contract tests validan payloads de first frame, first+last frame, 1080p y 9:16/16:9. Las referencias de sujeto y generales quedan deshabilitadas hasta verificar su contrato. Veo Fast queda reservado al tier `draft`; Veo estándar cubre `standard` y `final`. El registry conserva `paid_configuration_verified: false` y todos los tests son locales.

## 1. Alcance y decisión

Este documento ejecuta la primera fase solicitada en `Prompt_Codex_AlchifyVideoStudio.md`: inspección, contraste documental y diseño previo a código. El documento de técnicas sirve como requisitos de producción y contexto; sus afirmaciones sobre disponibilidad no sustituyen a la documentación oficial ni a una prueba en nuestra cuenta.

**Decisión:** crear `AlchifyVideoStudio/` como aplicación hermana dentro del repositorio. API y orquestación Python 3.11; UI Next.js/React/TypeScript; renderer Node con Remotion y FFmpeg. PostgreSQL como fuente de verdad y cola inicial; GCS para originales y resultados inmutables. Workers separados de telefonía, sin introducir Redis, Temporal o un framework de agentes en el MVP.

La unidad de producción es el shot. El camino principal es brief → guion → voz → tiempos → storyboard completo aprobado → clips → QA y recuperación local → montaje → QA final → MP4 y manifest. `voiceover` es el modo inicial. Runway se añade mediante contratos, sin acoplarlo al planner.

## 2. Inspección del repositorio y entorno

| Evidencia | Resultado | Reutilización propuesta |
|---|---|---|
| `Restaurantes/RestaurantesBackend/requirements.txt` | Python: FastAPI, SQLAlchemy 2, psycopg 3, Alembic, google-genai >=1.72,<2, google-cloud-storage | Patrones ADC, GCS, migraciones y pruebas; dependencias independientes y bloqueadas para Studio |
| `Restaurantes/RestaurantesBackend/Dockerfile` | Python 3.11, usuario no root, Uvicorn | Patrón de contenedor; no incluir render en el backend telefónico |
| `Restaurantes/RestaurantesBackend/alchify/llm/client.py` y `restaurant/runtime.py` | Cliente Vertex y lectura de assets GCS existentes | Referencia de integración, sin importar el runtime del restaurante |
| `AlchifyAdministrador/package.json` | Next 16.3.4, React 19.2.8, TS 5.9, Zod 4.5.4, Vitest | Convenciones de UI interna, autenticación y pruebas |
| `AlchifyAdministrador/README.md` | Sesiones internas, Cloud SQL y WIF documentados | Reutilizar patrones tras aislar permisos; no heredar credenciales iniciales |
| `.github/workflows/deploy-backend.yml` | GitHub Actions, WIF, Artifact Registry, Cloud Run, migraciones | Workflow propio filtrado por rutas de Studio |
| Runtime local | Node 24.14.1, Python 3.11.5, CLI gcloud y Docker disponibles | Desarrollo local; no se ha verificado el daemon de Docker |
| Media local | ffmpeg/ffprobe no encontrados en PATH | Instalarlos en imagen de media reproducible |
| Git | Árbol limpio antes de añadir este plan | No hay cambios de implementación previos que preservar |

Consultas de solo lectura a GCP verificadas:

- Proyecto activo `alchify`; APIs Vertex (`aiplatform`), Cloud Run, Storage, Secret Manager y Cloud SQL habilitadas.
- Tres servicios de restaurantes desplegados en `europe-southwest1`.
- Instancia `alchify-database`, PostgreSQL 16, `europe-southwest1`.
- Tres buckets de assets de restaurante en esa región; bucket de Cloud Build en US.
- Cloud Text-to-Speech y Cloud Tasks no aparecen en la lista de APIs habilitadas.

No se han creado recursos, inspeccionado valores secretos ni invocado generaciones de pago. Cuotas por modelo, acceso real a generación, ADC para la futura identidad de Studio, capacidad libre de Cloud SQL y configuración de facturación específica siguen pendientes de preflight. Tener la API habilitada no demuestra esas condiciones.

## 3. Proveedores: verificación y selección inicial

Las páginas de Vertex consultadas redirigen actualmente a documentación de Gemini Enterprise Agent Platform. Mantener el identificador de proveedor interno `vertex`, y resolver host, API version, región y modelo desde configuración.

| Función | ID/capacidad documentada | Decisión |
|---|---|---|
| Imagen estándar | `gemini-3.1-flash-image` | Storyboards y edición con identidad persistente; [ficha oficial](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-1-flash-image) |
| Imagen draft | `gemini-3.1-flash-lite-image`, GA, global, generación/edición, hasta 14 imágenes, salida 1K | Opcional tras contract test; no confundir con Flash-Lite de texto; [ficha Lite](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-1-flash-lite-image) |
| Imagen premium | Gemini 3 Pro Image | Evaluar para hero assets; fijar el ID exacto vigente al crear registry y probarlo, sin alias comercial; [ficha Pro](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-pro-image) |
| Vídeo estándar | `veo-3.1-fast-generate-001` | Primera opción de producción |
| Vídeo final | `veo-3.1-generate-001` | Hero y fallback elegible |
| Vídeo draft opcional | `veo-3.1-lite-generate-001` | Deshabilitado inicialmente hasta probar acceso y contrato |
| Música opcional | `lyria-3-clip-preview`, `lyria-3-pro-preview` | No bloquear MVP; comenzar con pista autorizada de biblioteca; [Lyria 3](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/lyria/lyria-3) |

La [ficha de Veo 3.1](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/veo/3-1-generate) documenta generación de 4/6/8 segundos, salida a 24 fps, 9:16 y 16:9, first/last frame, audio y extensión; Fast y calidad incluyen referencias. Lite está en Preview y excluye referencias. La ficha lista `us-central1`, fixed quota/provisioned throughput y no PayGo. Verificar el modo de consumo del proyecto. Hay inconsistencias: Lite muestra imagen no soportada en modalidades pero image-to-video en capacidades; tarifas mencionan resoluciones adicionales a las de la ficha Fast. No habilitar combinaciones basándose en precios o nombres solamente. Un contract test por combinación decide la elegibilidad efectiva.

**Corrección del documento de técnicas:** una prueba de aproximadamente cinco segundos se solicita como 4 o 6 segundos cuando el modelo solo admite esas duraciones. Se separan duración generada, intervalo aprovechable y duración de montaje. Referencias tampoco equivalen a control absoluto de identidad.

Endpoints Google: `generateContent` para Gemini; Veo usa `.../publishers/google/models/{model}:predictLongRunning` y `:fetchPredictOperation`, guardando el nombre de operación antes de continuar. El adapter traduce GCS/base64 y parámetros de imagen. Implementar sobre SDK oficial fijado o REST explícito, con tests de payload; [API RPC](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/reference/rpc), [image-to-video](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/generate-videos-from-an-image).

Voz: Cloud Text-to-Speech con voz es-ES seleccionada mediante listado real y prueba auditiva. Usar marcas SSML cuando la voz elegida las soporte; son marcas insertadas, no timestamps de palabras garantizados. Si faltan, alinear el guion con el audio renderizado. [SSML y timepoints](https://docs.cloud.google.com/text-to-speech/docs/ssml).

### Runway, fase 2

El [catálogo oficial](https://docs.dev.runwayml.com/guides/models/) confirma `seedance2_5`, `wan3` y Gen-4.5, además de modelos de imagen, vídeo y audio. Evaluar Gen-4.5 y Veo vía Runway con sus contratos específicos, sin trasladar capacidades de Vertex. Los límites de referencias de imagen/vídeo/audio, duración, resolución y combinaciones serán entradas del registry verificadas con la [referencia de inputs](https://docs.dev.runwayml.com/assets/inputs/).

El [Model Router](https://docs.dev.runwayml.com/model-routers/generating/) usa `/v1/generate/video` con configuración propia. Se tratará como estrategia compuesta: requiere límites compatibles con presupuesto, registrar modelo resuelto y coste, y no puede saltarse requisitos duros.

Recipes verificadas: [Product UGC](https://docs.dev.runwayml.com/recipes/product-ugc/), [Product Ad](https://docs.dev.runwayml.com/recipes/product-ad/), [Multi-Shot Video](https://docs.dev.runwayml.com/recipes/multi-shot-video/) y [Product Swap](https://docs.dev.runwayml.com/recipes/product-swap/). Serán estrategias opcionales comparadas con nuestra pipeline, no su implementación central. Una recipe que no exponga control suficiente por shot se usa para experimentos, nunca reemplaza silenciosamente el proyecto completo. Edit/extend/upscale/TTS/SFX tendrán capacidades separadas y pruebas antes de activarse.

## 4. Arquitectura y despliegue

```text
UI interna Next.js + CLI Python
             │ HTTP 202 / estado / eventos
        API Studio (FastAPI)
             │
       PostgreSQL Studio ── jobs, leases, eventos, ledger
             │
       worker Python ── planner/router/QA ── adapters Google/Runway
             │                                  │
       jobs de media/render ─────────────────── GCS
             │
       Node + Remotion + FFmpeg → MP4, captions, manifest
```

API y frontend en servicios independientes; UI puede seguir el patrón Next existente. Para inicio local: Compose con PostgreSQL, API, worker y renderer. En GCP: API Cloud Run, worker como Cloud Run Job acotado que drena trabajos disponibles; disparador periódico recupera trabajos pendientes, y API puede solicitar una ejecución inmediata. Varias ejecuciones son seguras gracias a leases de DB. No depender de un thread de fondo tras devolver HTTP. Un render largo se ejecuta como Job con recursos/timeout propios.

Crear base o esquema Studio con usuario restringido, migraciones propias y bucket privado dedicado. Reutilizar la instancia SQL solo después de medir margen de recursos; no mezclar tablas de costes creativos con facturación de restaurantes. Decidir ubicación de media según requisitos de residencia y capacidades reales: no heredar automáticamente Madrid para Veo.

```text
AlchifyVideoStudio/
  README.md, compose.yaml, .env.example
  api/pyproject.toml, migrations/
  api/studio/
    domain/          # Pydantic: fuente de verdad de schemas
    api/             # auth, projects, assets, jobs, takes, renders
    cli/             # create, estimate, resume, cancel, render, doctor
    creative/        # strategy, script, voice, shots, prompt compiler
    providers/       # protocols, vertex, tts, fake; runway en fase 2
    routing/         # registry, eligibility, scoring, health
    jobs/            # repository, leases, scheduler, recovery
    costs/           # quotes, reservations, settlement
    assets/          # ingest, resolution, versions, rights
    qa/              # technical, multimodal, policy
    media/           # probe, trim, audio, alignment, render dispatch
  web/               # Next.js, React, inspector y player
  render/            # composición compartida con preview
  contracts/         # JSON Schema/OpenAPI/TS generados
  config/            # registry, tarifas, presets versionados
  campaigns/restaurante-no-contesta/brief.yaml
  tests/             # unit, contract, integration, recovery, render
  fixtures/          # medios pequeños y manifests golden
```

## 5. Representación intermedia

Pydantic valida entradas y genera JSON Schema/OpenAPI; tipos TS derivados, sin duplicar schemas manualmente. Todos los objetos persistentes llevan `id`, `schemaVersion`, `revision`, `createdAt`, `updatedAt`. Fechas UTC. Dinero entero en micro-USD con moneda y tarifa; muestras de audio y frames enteros para sincronización.

| Esquema | Campos mínimos y reglas |
|---|---|
| VideoProject | briefId, scriptId, voiceTrackId, shotPlanId, timelineId, ownerId, status, format, budgetPolicy, registryRevision; revisión congelada por run |
| CreativeBrief | objective, audience, language, productClaims, CTA, targetDuration, format, style, brandAssetRefs, actorId, constraints; afirmaciones comerciales autorizadas |
| Script | concept, orderedBlocks con purpose hook/problem/solution/demonstration/proof/benefit/cta, text, voiceSegmentId, hookVariants; texto versionado |
| VoiceTrack | assetRef, voiceProvider/voiceId, sampleRate, sampleCount, segments con start/end samples, words opcionales, trimMap, generation metadata |
| ShotPlan | orderedSceneIds, voiceRevision, target frame rate, coverage; toda la narración queda cubierta |
| Scene | purpose, visualType, actorId, locationId, action, shotType, subjectMotion, cameraMotion, lighting, style, constraints, speechMode, voiceSegmentId, assetRefs, modelRequirements, storyboardRef, takes, selectedTakeId |
| Asset | logicalId, version, kind, sha256, storageObject + generation, mime, bytes, dimensiones/duración, parentRefs, consent/licence/provenance, approvalState |
| AssetReference | logicalId, exactVersion, role character/location/ui/pose/style/voice/first_frame/last_frame, hash; resolver falla ante ambigüedad |
| ModelRequirements | operation, identityStrength, minReferences por modalidad, firstLastFrame, nativeAudio, duration, resolution, aspectRatio, qualityTier, regionPolicy |
| GenerationRequest | projectRevision, sceneId, stage, resolvedInputRefs, requirements, compiledPrompt, negativePrompt, seed opcional, quoteId, dedupKey |
| GenerationTake | requestId, provider/model/region/API version, operationId, inputs, prompt, seed, outputRefs, generatedDuration, latency, estimate/actualCost, qaId, rejectReasons, selected |
| QAEvaluation | targetRef/hash, evaluator/model/version, rubricVersion, criterionScores, confidence, evidence timestamps, hardFailures, decision, repairAction |
| Timeline | fps racional, dimensions, durationFrames, tracks y clips con source trim/start/end, audio samples, captions, overlays, transitions, safeAreas |
| RenderOutput | manifestHash, engineVersions, containerDigest, outputRef/hash, probe, finalQAId, renderCost, status |

`speechMode` admite `voiceover | native_dialogue | lipsync`; MVP rechaza los otros modos con explicación de capacidad no implementada. Cambiar el guion invalida voz y dependencias; cambiar un take invalida solo timeline/render dependiente. `selectedTakeId` y flags se actualizan en una transacción; máximo una selección por escena y revisión.

## 6. Contratos de proveedores y compilación

Contratos de diseño, no implementación en esta fase:

- `capabilities(context) -> ModelCapability[]`
- `estimate(request) -> Quote` con expiración, moneda, máximo conservador y tarifa.
- `submit(request, attemptKey) -> OperationHandle`.
- `poll(handle) -> pending | succeeded(outputs, usage) | failed(error)`.
- `cancel(handle) -> cancelled | unsupported | already_finished`.
- `normalizeError(error) -> auth | quota | transient | invalid | policy | ambiguous_submit`.

ImageProvider, VideoProvider, TTSProvider, MusicProvider, QAProvider y RenderProvider comparten metadatos, no fingen tener las mismas entradas. El fake implementa resultados y fallos deterministas sin red.

Prompt compiler: restricciones críticas → sujeto identificado → acción única → escena/luz → plano/cámara única → estilo → constraints específicos. Subject motion y camera motion son campos independientes. Prompt visual en inglés por compatibilidad documentada, guion español preservado. Resolver IDs antes de compilar parámetros; no introducir rutas en texto. Una capability no admitida se rechaza, nunca se elimina silenciosamente. Guardar prompt, parámetros exactos saneados, revisión del compilador y referencias por hash.

## 7. Model Router

Registry versionado: provider, modelId, API version, region, operations, combinaciones permitidas, duraciones, resolución/fps, referencias por rol/modalidad, audio, lifecycle, accessVerifiedAt, quota, prices, p50/p95 latency, health, métricas por sceneType. Separar `documented` de `verifiedInProject`.

1. Aplicar hard eligibility: operación, identidad, referencias, duración soportada que cubra el objetivo, formato, región, modo de consumo y acceso.
2. Excluir modelos sin tarifa vigente, sin presupuesto suficiente o con circuito abierto.
3. Score inicial normalizado: calidad .30 + identidad .20 + éxito histórico .20 − coste .20 − latencia .10. Pesos configurables por tier. Históricos escasos usan prior, no un éxito aislado como certeza.
4. Orden estable por score y modelId; guardar candidatos y razones de rechazo.
5. Reservar coste antes de submit. Para fallo recuperable, siguiente candidato elegible o retry limitado. Ningún fallback relaja identidad o cambia de región por su cuenta.

B-roll prioriza coste; hero calidad; varias referencias priorizan capacidad real; first/last requiere ambos controles; identidad implica storyboard aprobado e image-to-video. Override manual pasa por los mismos gates. Health y semáforos por proveedor/modelo/región viven en DB para todas las réplicas. No habilitar modelos nuevos automáticamente al cambiar el catálogo.

## 8. Jobs, estados, recuperación y cancelación

Proyecto: `draft → validated → scripted → voiced → planned → storyboard_ready → generating → assembling → rendering → final_qa → completed`. Estados laterales: `needs_review`, `budget_blocked`, `failed`, `cancel_requested`, `cancelled`.

Job: `queued → leased → submitting → submitted → polling → succeeded`; salidas `retry_wait`, `failed`, `cancelled`, `submission_unknown`. Cada stage declara dependencias, inputHash, output refs y versión. Una barrera obliga a aprobar todos los storyboards antes de lanzar clips.

- Adquirir lease atómico con PostgreSQL `FOR UPDATE SKIP LOCKED`; `leaseOwner`, vencimiento, heartbeat y fencing token impiden que un worker antiguo confirme resultados.
- Clave única por project revision/stage/scene/attempt; hash de dedup incluye modelo, parámetros, refs y seed. Takes distintos añaden variant nonce para no colapsar variantes.
- Insertar intención y reserva presupuestaria en transacción antes de la llamada externa; persistir operation ID al recibirlo. Polls son trabajos cortos con `nextRunAt`.
- Backoff exponencial con jitter, límite configurable y respeto a Retry-After. No reintentar 401/403, input inválido ni rechazo de contenido como si fueran 429.
- Si la conexión cae después de enviar y antes de recibir ID, no reenviar ciegamente. Usar idempotencia del proveedor si existe; de lo contrario `submission_unknown`, reconciliación y reserva retenida. Exactly-once remoto no puede prometerse sin contrato del proveedor.
- Al reiniciar, recuperar leases vencidos; operaciones conocidas se consultan sin generar otra vez. El scheduler periódico cubre una caída entre guardar job y solicitar ejecución.
- Cancelar deja de programar dependencias, intenta cancelación remota cuando existe y registra operaciones aún facturables. Resultado tardío se conserva sin reactivar el proyecto.
- Eventos persistentes permiten UI por polling/SSE; HTTP devuelve 202 y jobId. Los costes y resultados sobreviven a reinicios.

## 9. Asset Library y manifest

La estructura propuesta de biblioteca se mantiene como clasificación, no como identidad de archivos. Tipos: brand, avatar, character_sheet, expression, outfit, voice, location, ui, phone, prop, music, sfx, reference_ad, prompt_preset.

Ingest verifica MIME por contenido, límites, dimensiones/duración mediante probe, hash y permisos. Original inmutable, derivados enlazados por parentRefs. Avatar master → character sheet → expresiones mediante edición; nunca regenerar identidad desde descripción en cada plano. Marcar recursos aprobados y rights/consent válidos para el uso requerido. Capturas de UI y logos se componen como overlays auténticos siempre que sea posible.

GCS: `studio/assets/{logicalId}/{version}/{sha256}.{ext}` y `studio/projects/{id}/runs/{revision}/...`; originales no públicos. Signed URLs se generan al resolver, no se guardan como identidad ni dentro del manifest permanente. Caché por contenido y ámbito de autorización.

`project.manifest.json` contiene: schemaVersion, project/run revision, brief y script congelados, voz y timings, escenas, takes seleccionados, todas las referencias exactas con hash/object generation, timeline, captions, gains/ducking, CTA, fuentes tipográficas, LUTs, políticas, registry/pricing versions, ledger, build commit, container digest y versiones del renderer/FFmpeg. Incluye artefactos generados, no solo prompts.

Renderizar un manifest no llama a IA. La reproducibilidad audiovisual requiere conservar todos sus medios. Repetir prompts/seed no garantiza regenerar los mismos clips. Igualdad binaria de MP4 solo se promete con toolchain/metadata/encoder fijados y test específico; entre máquinas se verifica equivalencia de frames/audio.

## 10. Voz, timeline, render y QA

Generar la narración, detectar silencios y conservar mapa de edición; realinear después de cualquier recorte. Tiempos en samples; conversión a frames mediante fronteras acumuladas evita deriva por redondeos. Un tramo de 4.5 s puede usar un clip de 6 s con trim. Si la voz excede el objetivo, ajustar guion/locución o repartir en más planos, sin acelerar arbitrariamente.

Remotion comparte composición entre Player y renderer, con captions, mockup, UI real y end card. Render server-side vía [renderMedia](https://www.remotion.dev/docs/renderer/render-media). FFmpeg se encarga de probe, normalización, recortes, extracción, mezcla y codificación; ejecutar argumentos como arrays sin shell. Imagen de render con binarios y fuentes fijados. Evaluar [licencia de Remotion](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md) para el uso interno real antes de incorporarlo al coste operativo; no asumir que es gratis para cualquier empresa.

Perfil inicial propuesto: vertical 1080×1920, 24 fps para evitar conversión innecesaria de Veo, H.264/AAC, audio 48 kHz, captions SRT y quemados. Perfil 30 fps opcional con conversión explícita. Objetivo de mezcla configurable de −16 LUFS y pico verdadero ≤−1 dBTP; música con ducking bajo voz. Estas son decisiones del producto, no garantías del proveedor.

QA desde MVP:

- Técnico: decodificación, duración/frame count, huecos, negros/congelados inesperados, clipping, silencios, safe areas, captions fuera de tiempo, CTA presente. Diferenciar freezes intencionales de fallos.
- Multimodal: identidad, anatomía, adherencia, continuidad, fidelidad de producto, movimiento, framing y speech cuando aplique. Evaluar storyboard completo y clips con frames/ventanas temporales; un muestreo escaso no basta para detectar flicker.
- Pesos iniciales: identidad 25%, anatomía 20%, adherencia 15%, continuidad 10%, estabilidad 10%, marca/UI 10%, framing 5%, audio 5%; renormalizar criterios no aplicables. Umbral inicial 0.80, sujeto a calibración con etiquetas humanas.
- Fallo duro de logo/UI, identidad, media inválida o baja confianza bloquea selección aunque la media sea alta. Guardar evidencia y versión del evaluador. Un LLM no certifica que un clip carece de errores.
- Máximo configurable de dos regeneraciones automáticas iniciales por escena. Primero corregir dirección, luego fallback elegible; trim o B-roll solo si mantiene sentido y cobertura. Edit/extend/salvage avanzado es fase posterior.
- Revisión humana disponible en `needs_review`; nunca aumentar presupuesto o aceptar un fallo grave para que autopilot termine.

## 11. Costes y límites

`estimate` calcula intervalo esperado y máximo conservador antes de ejecutar. Incluye tokens de planificación/QA, imágenes y referencias, voz/alineación, duración completa generada × takes, intentos adicionales, música/SFX, edit/upscale, render, storage y transferencia. Tarifas versionadas con unidad, fecha y fuente; [precios Google](https://cloud.google.com/vertex-ai/generative-ai/pricing). No fijar un precio a partir del rótulo ambiguo «count» sin confirmar unidad/SKU. No confundir segundos montados con generados.

Ledger: quoted, reserved, incurred_estimate, billed_actual, released; uso real desconocido queda null, nunca cero. Reconciliar con usage o facturación cuando se pueda atribuir; separar costes compartidos y estimados. No llamar «real» a tokens/segundos multiplicados por tarifa si no hay liquidación verificable.

Guard transaccional de proyecto Y escena: `incurred + outstanding reservations + nextMax <= budget`. Cada worker reserva antes de gastar; reintentos y fallback requieren nueva reserva. Además, max retries, max takes y reserva para render final. Interrupción ambigua conserva reserva. El usuario ve gasto, comprometido y disponible. Un límite local previene nuevos envíos; no anula un gasto ya aceptado remotamente.

## 12. UI y API mínimas

UI: Projects/estado/coste → Brief → Asset Library → Storyboard → Scene Inspector y comparación de takes → Timeline Preview → Render/Export/Costs. Se pueden consolidar pestañas inicialmente, manteniendo esas funciones. Formularios en español, registro de fallos legible, progreso por stage.

Acciones: importar/registrar assets, crear brief, estimar, iniciar/resumir/cancelar, aprobar storyboard, regenerar escena, seleccionar take, override elegible, previsualizar y exportar. Cada mutación incluye expectedRevision para detectar conflictos. Selección nueva invalida render antiguo, que sigue archivado.

API: `POST /projects`, `/projects/{id}/estimate`, `/projects/{id}/runs`, `/runs/{id}/cancel`, `/scenes/{id}/takes`, `/scenes/{id}/selection`, `/assets`, `/renders`; GET para estado/medios/eventos. Autenticación interna, roles viewer/editor/operator, comprobación de ownership en servidor y protección CSRF para sesiones con cookie. No credenciales cloud ni URLs permanentes públicas en frontend.

## 13. Configuración y secretos

Variables propuestas: `STUDIO_DATABASE_URL`, `STUDIO_GCP_PROJECT=alchify`, `STUDIO_GCS_BUCKET`, `STUDIO_IMAGE_LOCATION`, `STUDIO_VIDEO_LOCATION`, `STUDIO_TTS_VOICE`, `STUDIO_TTS_LANGUAGE=es-ES`, `STUDIO_REGISTRY_PATH`, `STUDIO_PRICEBOOK_PATH`, `STUDIO_PROVIDER_CONCURRENCY`, `STUDIO_JOB_LEASE_SECONDS`, `STUDIO_MAX_PROJECT_USD`, `STUDIO_MAX_SCENE_USD`, `STUDIO_MAX_RETRIES`, `STUDIO_RENDER_IMAGE`, `STUDIO_FFMPEG_PATH`, `STUDIO_FFPROBE_PATH`, `STUDIO_AUTH_SECRET`, `STUDIO_ALLOWED_ORIGINS`.

ADC local; service account dedicada en Cloud Run; WIF en CI. Runway: `RUNWAYML_API_SECRET` en Secret Manager/env, nunca repo. IAM de mínimo acceso a bucket Studio y DB Studio; separado de restaurantes. Habilitar TTS en fase de infraestructura si se elige este adapter. GCS uploads y enlaces temporales acotados por tamaño/tiempo. SSRF: no descargar URLs arbitrarias a redes internas, validar redirects y host. Guardar provenance/C2PA recibido y las transformaciones aplicadas, sin afirmar que reencode conserva firmas del original.

## 14. Pruebas y criterios de aceptación

| Suite | Comportamiento que debe demostrar |
|---|---|
| Schemas/compiler | Rechaza referencias sin versión, tiempos inválidos, modos no implementados; prompt mantiene identidad y cámara separadas |
| Router | Excluye formato/región/capacidades incompatibles; fallback real a otro candidato; override no evade gates |
| Provider contract | Payload y normalización de polling/fallo/usage contra fixtures oficiales; límites por combinación |
| Fake e integración local | Brief → MP4 con fixtures deterministas, sin red ni coste |
| Budget en PostgreSQL | Dos workers concurrentes no sobrepasan el saldo; reserva sobrevive a submit ambiguo |
| Recovery | Matar worker tras submit y tras resultado; recuperar operación conocida sin nuevo submit; fencing evita writes tardíos |
| Cancel/rate limit | Cancelación no reabre DAG; 429 aplica backoff; 403 no entra en bucle |
| Render real | Clips fixture, voz, música y captions; validar probe y frames/audio dentro de tolerancia; no limitarse a mock del renderer |
| Manifest golden | Migración schema, hashes, round-trip, cambio de take invalida solo descendientes |
| QA | Fixtures buenos/malos, rechazo por hard failure y baja confianza; límites del muestreo documentados |
| Vertex opt-in | Still + image-to-video corto + TTS y QA reales, IDs de operación y costes; requiere flag explícito y pequeño presupuesto |
| UI | Auth/ownership negativo, crear proyecto, seleccionar take, conflictos de revisión, estado y export |

CI normal ejecuta sin credenciales ni llamadas pagadas. Suite pagada separada, manual, con `STUDIO_LIVE_TESTS=1`, allowlist de proyecto/modelos y presupuesto específico. No se ejecutaron tests de aplicación en esta fase porque solo se añade un documento.

## 15. Complejidad, riesgos y capacidades no fiables

| Módulo | Complejidad | Riesgo principal |
|---|---|---|
| CRUD/IR/manifest | Baja-media | Evolución de schemas y assets mutables |
| Biblioteca | Media | Versiones, permisos y referencias contradictorias |
| Planner/compiler | Media | Guion fuera de duración o promesas comerciales inventadas |
| Adapter Google | Media | Acceso, cuotas, diferencias regionales/documentales |
| Jobs/ledger | Alta | Duplicar generación tras caída y exceso de gasto concurrente |
| Voz/alineación | Media-alta | Timestamps tras trims y naturalidad |
| Render | Media-alta | Fuentes/codecs, sincronía y memoria |
| QA/identidad | Alta | Falsos positivos/negativos y drift no detectado |
| Autocuración | Alta | Reintentos que no mejoran o cambian significado |
| Runway/recipes | Media-alta | Contratos heterogéneos y costes opacos |

Las partes más fáciles son schemas, CRUD, presets, prompts y composición de logos/CTA. El riesgo central está en calidad visual consistente, recuperación de side effects remotos, presupuesto concurrente y alineación audiovisual.

No automatizar ciegamente: manos/caras, texto y UI generada dentro de un móvil en movimiento, lip-sync largo, continuidad perfecta entre escenas, clonación de voz, cumplimiento de todos los detalles de un prompt, equivalencia entre modelos, ni evaluación multimodal como certificado de calidad. Preservar inspección y fallos explícitos.

Parametrizar modelos/endpoint/región, capabilities combinadas, prompts, pesos de QA, límites/tarifas, voz, tiempos y formato. Mantener invariantes de identidad, derechos, coste y trazabilidad fuera de prompts editables.

## 16. Reference ads y variantes posteriores

Ingest de referencias propias/autorizadas → transcript → detección de cortes → keyframes → análisis de hook/pacing/variedad → `ReferencePattern` versionado con duraciones relativas y roles narrativos. El generador usa ese patrón abstracto, no reutiliza identidad/texto literal. Guardar procedencia y autorización.

Variantes de hook comparten escenas y assets inmutables del cuerpo. Si cambia duración del hook, recomponer offsets de voz/timeline sin regenerar el cuerpo; mantener narración modular con límites de frase para evitar cortar palabras. CTA, relación de aspecto y voz generan revisiones con dependencias explícitas.

## 17. Plan de commits y salida verificable por fase

1. **docs(studio): arquitectura y preflight** — este documento. Siguiente: doctor de dependencias, ADC, región/cuota, tarifas, contrato de modelos, decisión de licencia y recursos separados. Salida: configuración validada sin gasto implícito.
2. **feat(studio): domain and local foundation** — carpeta independiente, dependencias bloqueadas, schemas, migraciones, CLI, fake, fixtures. Salida: validar/estimar brief y persistir proyecto; unit tests.
3. **feat(studio): durable jobs and budget ledger** — leases, DAG, idempotencia local, estados ambiguos, cancelación y reservas. Salida: pipeline fake recuperable tras caída, con tests concurrentes.
4. **feat(studio): assets and deterministic render** — ingest versionado, manifest y render fixture con Remotion/FFmpeg, captions/audio/CTA. Salida: MP4 reproducible sin IA y render test. Este paso descubre problemas de media antes de gastar en Veo.
5. **feat(studio): Google creative and voice** — planner estructurado, TTS/alineación, timings y shot plan. Salida: brief → narración y plan válido; tests locales y smoke opt-in.
6. **feat(studio): storyboards and Vertex video** — imagen por shot, QA de stills, barrera de aprobación, routing/submit/poll, ingest de clips. Salida: un shot real persistido; luego varias escenas sin bloquear HTTP.
7. **feat(studio): bounded autopilot and final QA** — selección, retries locales/fallback, mezcla/render, QA final y coste. Salida: primer Reel end-to-end y manifest, con fallos recuperables explícitos.
8. **feat(studio): inspection UI** — proyectos, assets, brief, storyboard, takes, preview, costes/export. Salida: operación manual y autopilot sobre mismos contratos, pruebas UI.
9. **ops(studio): isolated deployment** — CI, service accounts, bucket/DB, Jobs, scheduler, observabilidad, backup/retención. Salida: servicio interno desplegable sin modificar telefonía. Revisar permisos y smoke de entorno.
10. **feat(studio): Runway adapters** — contract tests, modelos elegibles, router opcional, recipes comparadas con baseline. Salida: cambiar proveedor de una escena sin cambiar IR/render.
11. **feat(studio): advanced recovery and variants** — salvage/edit/extend, patrones de referencias, hooks A/B e históricos calibrados. Salida: campañas con reutilización y mejora medible del coste por take aceptado.

**MVP Vertex-first completo = fases 1–9.** El primer Reel llega en fase 7 por CLI, antes de completar UI y despliegue. No presentar una pipeline fake como producción real.

### Camino más corto al primer Reel real

Brief de «restaurante que no contesta», 20–25 segundos aproximados, voiceover es-ES, un avatar master autorizado, un restaurante, captura real y logo. Cuatro planos: hook/problema, solución, demostración y beneficio/CTA; imagen o clip por plano y end card determinista. Storyboards primero; un take inicial por plano y hasta dos intentos adicionales dentro del presupuesto, más variantes del hook cuando proceda. Música autorizada de biblioteca. Generar duraciones compatibles y recortar según voz.

Comando objetivo: `alchify-video create campaigns/restaurante-no-contesta/brief.yaml --autopilot`. Produce MP4, SRT, manifest, ledger y reporte QA, o termina en estado explícito revisable conservando todo lo ya generado. No depende de editar manualmente ni de volver a producir todo por un fallo en un plano.
