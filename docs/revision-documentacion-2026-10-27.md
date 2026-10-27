# Revisión documental — 27 de octubre de 2026

## Alcance y criterio

Se inventariaron **76 documentos versionados** del producto, operación y ejemplos,
excluyendo skills de herramientas, cachés y dependencias. Se contrastaron las guías
operativas con manifiestos, código, modelos, migraciones, pruebas y workflows.
Los planes e informes fechados se clasificaron como históricos: sus evidencias
no se reescriben como si fueran resultados actuales. Los ejemplos de clínica siguen
siendo datos ficticios, separados de restaurantes.

Se añadieron un índice, arquitectura, modelo de datos y guía de pruebas. Este
informe registra la revisión; no es un certificado de disponibilidad de proveedores,
configuración actual de todos los servicios o ejecución E2E de cada componente.

## Correcciones principales

- Alta: carta estructurada fuera del bootstrap, indicadores de productos, nueve
  políticas y seis SID, prompt compatible, cocina, canales y dispatcher por tenant.
  Evita heredar de la demo una modalidad activa o un mínimo sin revisar.
- Estructura: rutas de sectores, paquetes realmente presentes y diferencias entre
  nombre visible y slug. MCP/Video Studio/Negocio no están incluidos como paquetes.
- Datos: head de restaurantes `b9d2e3f4a5c6` y de clínicas `clinic_0001`, relaciones
  de pedidos, histórico, eventos/outbox y separación de políticas BD/entorno.
- Configuración: 107 entradas, 14 grupos de catálogo y grupo adicional; editor real
  de Cloud Run, aplicación por revisión y límites de validación de SID.
- Operación: bootstrap/seed separados de Alembic; Scheduler de notificaciones
  distinto del Job económico; orden estricto de backend y clientes cuando cambian contratos.
- Aplicación: Carta, acciones desde Avisos, pedidos, rutas y eliminación de
  instrucciones iniciales de Expo que no corresponden al proyecto.
- Administrador/web: límites del panel, Stripe del servicio frente al pago presencial
  de pedidos, demos locales y comandos/manifiestos reales.
- Clínicas: instantánea de origen y resultados históricos no equivalen al estado
  actual ni incorporan la evolución de pedidos de restaurantes.
- Modelos y voz: configuración del adaptador, sin presentar un listado antiguo
  como catálogo vigente del proveedor; no prometer fallback WAV en modo dinámico.

## Verificación realizada en esta pasada

- `python -m alembic heads`, desde restaurantes: `b9d2e3f4a5c6`.
- `python -m alembic heads`, desde clínicas: `clinic_0001`.
- Backend: `python -m pytest -q tests/test_environment_catalog.py tests/test_deployment_environment.py tests/test_pedidos_carta.py`: **29 passed**.
- Catálogos backend/administrador iguales; recuentos de grupos y variables contrastados.
- Scripts npm y rutas de pruebas citadas comprobados; placeholders del prompt de ejemplo válidos.
- **81 documentos** incluidos los nuevos; **293 enlaces locales** comprobados sin destinos ausentes.
- Caracteres de control, cierres de bloques de código y `git diff --check` sin errores.

No se ejecutaron las suites completas, builds, pruebas con PostgreSQL destructivas,
llamadas, WhatsApp real ni despliegues: los cambios de esta pasada son Markdown.
Los recuentos de otros informes conservan su fecha; no son comprobaciones de esta revisión.

## Límites operativos documentados

- Compose no exporta las nuevas `ORDERS_*` por defecto: se documenta override local;
  esta revisión no modifica Compose ni activa transportes.
- El alta y el workflow no crean automáticamente carta o Scheduler de notificaciones.
- Vercel Git no espera al workflow backend; separar publicaciones si el contrato lo exige.
- El workflow de Video Studio apunta a una carpeta no incluida; no se ejecutó ni se corrigió código ajeno a esta pasada.
- Las guías no sustituyen consultar la revisión/entorno reales antes de copiar un restaurante.
- No se modificaron objetos GCS, datos/configuración de producción ni archivos de contexto externos al repositorio.

## Inventario

«Conservado» significa que no se identificó una actualización necesaria dentro
de este alcance; no implica una prueba de ejecución de sus instrucciones.

| Documento | Tratamiento |
|---|---|
| [AGENTS.md](../AGENTS.md) | Actualizado y contrastado |
| [AlchifyAdministrador/AGENTS.md](../AlchifyAdministrador/AGENTS.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyAdministrador/README.md](../AlchifyAdministrador/README.md) | Actualizado y contrastado |
| [AlchifyAdministrador/docs/operacion.md](../AlchifyAdministrador/docs/operacion.md) | Actualizado y contrastado |
| [AlchifyAplicacion/DESIGN.md](../AlchifyAplicacion/DESIGN.md) | Actualizado y contrastado |
| [AlchifyAplicacion/PRODUCT.md](../AlchifyAplicacion/PRODUCT.md) | Actualizado y contrastado |
| [AlchifyAplicacion/README.md](../AlchifyAplicacion/README.md) | Actualizado y contrastado |
| [AlchifyAplicacion/Web/AGENTS.md](../AlchifyAplicacion/Web/AGENTS.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyAplicacion/Web/CLAUDE.md](../AlchifyAplicacion/Web/CLAUDE.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyAplicacion/Web/README.md](../AlchifyAplicacion/Web/README.md) | Actualizado y contrastado |
| [AlchifyAplicacion/Web/docs/APK_PRIVADA_ANDROID.md](../AlchifyAplicacion/Web/docs/APK_PRIVADA_ANDROID.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyAplicacion/Web/docs/RESERVATION_FLOOR_PLAN.md](../AlchifyAplicacion/Web/docs/RESERVATION_FLOOR_PLAN.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyAplicacion/Web/docs/screenshots/README.md](../AlchifyAplicacion/Web/docs/screenshots/README.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyWeb/AGENTS.md](../AlchifyWeb/AGENTS.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyWeb/CLAUDE.md](../AlchifyWeb/CLAUDE.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyWeb/DEMOS.md](../AlchifyWeb/DEMOS.md) | Actualizado y contrastado |
| [AlchifyWeb/DESIGN.md](../AlchifyWeb/DESIGN.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [AlchifyWeb/PRODUCT.md](../AlchifyWeb/PRODUCT.md) | Actualizado y contrastado |
| [AlchifyWeb/README.md](../AlchifyWeb/README.md) | Actualizado y contrastado |
| [Clinicas/ClinicasBackend/AGENTS.md](../Clinicas/ClinicasBackend/AGENTS.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/README.md](../Clinicas/ClinicasBackend/README.md) | Actualizado y contrastado |
| [Clinicas/ClinicasBackend/docs/architecture.md](../Clinicas/ClinicasBackend/docs/architecture.md) | Actualizado y contrastado |
| [Clinicas/ClinicasBackend/docs/clinica-alchify-call.md](../Clinicas/ClinicasBackend/docs/clinica-alchify-call.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/docs/cloud-run.md](../Clinicas/ClinicasBackend/docs/cloud-run.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/docs/environment-matrix.md](../Clinicas/ClinicasBackend/docs/environment-matrix.md) | Actualizado y contrastado |
| [Clinicas/ClinicasBackend/docs/verification.md](../Clinicas/ClinicasBackend/docs/verification.md) | Actualizado y contrastado |
| [Clinicas/ClinicasBackend/examples/assets/context/clinica.md](../Clinicas/ClinicasBackend/examples/assets/context/clinica.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/assets/prompts/system.md](../Clinicas/ClinicasBackend/examples/assets/prompts/system.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/clinica-alchify/README.md](../Clinicas/ClinicasBackend/examples/clinica-alchify/README.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/clinica_alchify.md](../Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/clinica_alchify.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/horario.md](../Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/horario.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/preguntas_frecuentes.md](../Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/preguntas_frecuentes.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/tratamientos.md](../Clinicas/ClinicasBackend/examples/clinica-alchify/assets/context/tratamientos.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/clinica-alchify/assets/instructions/clinic.md](../Clinicas/ClinicasBackend/examples/clinica-alchify/assets/instructions/clinic.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/ClinicasBackend/examples/clinica-alchify/assets/prompts/system.md](../Clinicas/ClinicasBackend/examples/clinica-alchify/assets/prompts/system.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Clinicas/README.md](../Clinicas/README.md) | Actualizado y contrastado |
| [README.md](../README.md) | Actualizado y contrastado |
| [Restaurantes/RestaurantesBackend/AGENTS.md](../Restaurantes/RestaurantesBackend/AGENTS.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Restaurantes/RestaurantesBackend/README.md](../Restaurantes/RestaurantesBackend/README.md) | Actualizado y contrastado |
| [Restaurantes/RestaurantesBackend/docs/call-economics.md](../Restaurantes/RestaurantesBackend/docs/call-economics.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [Restaurantes/RestaurantesBackend/docs/saludo-live.md](../Restaurantes/RestaurantesBackend/docs/saludo-live.md) | Actualizado y contrastado |
| [Restaurantes/RestaurantesBackend/scripts/system_prompt.example.md](../Restaurantes/RestaurantesBackend/scripts/system_prompt.example.md) | Actualizado y contrastado |
| [Restaurantes/RestaurantesBackend/tests/guion_pruebas_e2e.md](../Restaurantes/RestaurantesBackend/tests/guion_pruebas_e2e.md) | Actualizado y contrastado |
| [Restaurantes/RestaurantesBackend/tests/postgresql_migration_validation.md](../Restaurantes/RestaurantesBackend/tests/postgresql_migration_validation.md) | Referencia histórica señalizada |
| [Restaurantes/RestaurantesBackend/tests/refactor_baseline.md](../Restaurantes/RestaurantesBackend/tests/refactor_baseline.md) | Referencia histórica señalizada |
| [Restaurantes/RestaurantesBackend/tests/refactor_validation.md](../Restaurantes/RestaurantesBackend/tests/refactor_validation.md) | Referencia histórica señalizada |
| [Restaurantes/RestaurantesRealtimeTest/README.md](../Restaurantes/RestaurantesRealtimeTest/README.md) | Actualizado y contrastado |
| [docs/AlchifyVideoStudio-plan.md](AlchifyVideoStudio-plan.md) | Referencia histórica señalizada |
| [docs/PLAN_API_GESTION_RESTAURANTE.md](PLAN_API_GESTION_RESTAURANTE.md) | Referencia histórica señalizada |
| [docs/PLAN_HISTORIAL_LLAMADAS.md](PLAN_HISTORIAL_LLAMADAS.md) | Referencia histórica señalizada |
| [docs/PLAN_MIGRACION_POSTGRESQL_DOCKER.md](PLAN_MIGRACION_POSTGRESQL_DOCKER.md) | Referencia histórica señalizada |
| [docs/PLAN_REFACTORIZACION_ALCHIFY_BACKEND.md](PLAN_REFACTORIZACION_ALCHIFY_BACKEND.md) | Referencia histórica señalizada |
| [docs/PLAN_TRANSFERENCIA_CAMARERO.md](PLAN_TRANSFERENCIA_CAMARERO.md) | Referencia histórica señalizada |
| [docs/ROOT_CAUSE_ANALYSIS.md](ROOT_CAUSE_ANALYSIS.md) | Referencia histórica señalizada |
| [docs/alta-la-chalana.md](alta-la-chalana.md) | Referencia histórica señalizada |
| [docs/alta-nuevo-cliente.md](alta-nuevo-cliente.md) | Actualizado y contrastado |
| [docs/auditoria-zonas-horarias-2026-10-04.md](auditoria-zonas-horarias-2026-10-04.md) | Referencia histórica señalizada |
| [docs/build.md](build.md) | Actualizado y contrastado |
| [docs/cloud-run-coste-minimo.md](cloud-run-coste-minimo.md) | Actualizado y contrastado |
| [docs/cloud-run.md](cloud-run.md) | Actualizado y contrastado |
| [docs/database-operations.md](database-operations.md) | Actualizado y contrastado |
| [docs/despliegue_caprichos.md](despliegue_caprichos.md) | Referencia histórica señalizada |
| [docs/despliegue_terra_astur_aviles.md](despliegue_terra_astur_aviles.md) | Referencia histórica señalizada |
| [docs/diagnostico-antelacion-minima-2026-10-04.md](diagnostico-antelacion-minima-2026-10-04.md) | Referencia histórica señalizada |
| [docs/docker-arranque-local.md](docker-arranque-local.md) | Actualizado y contrastado |
| [docs/environment-catalog.md](environment-catalog.md) | Actualizado y contrastado |
| [docs/implantacion-ronda14.md](implantacion-ronda14.md) | Referencia histórica señalizada |
| [docs/incident-2026-10-01-llamadas.md](incident-2026-10-01-llamadas.md) | Referencia histórica señalizada |
| [docs/modelos-gemini-live.md](modelos-gemini-live.md) | Actualizado y contrastado |
| [docs/multi-restaurant.md](multi-restaurant.md) | Actualizado y contrastado |
| [docs/pedidos.md](pedidos.md) | Actualizado y contrastado |
| [docs/planes-y-consumo.md](planes-y-consumo.md) | Actualizado y contrastado |
| [docs/politica-fechas.md](politica-fechas.md) | Actualizado y contrastado |
| [docs/reservas.md](reservas.md) | Actualizado y contrastado |
| [docs/tutorial-suscripciones-y-pagos.md](tutorial-suscripciones-y-pagos.md) | Conservado; ejemplos, diseño o guía sin discrepancia identificada |
| [docs/whatsapp-chatbot.md](whatsapp-chatbot.md) | Actualizado y contrastado |
| [docs/README.md](README.md) | Nuevo documento de referencia |
| [docs/arquitectura.md](arquitectura.md) | Nuevo documento de referencia |
| [docs/modelo-de-datos.md](modelo-de-datos.md) | Nuevo documento de referencia |
| [docs/pruebas.md](pruebas.md) | Nuevo documento de referencia |
| [docs/revision-documentacion-2026-10-27.md](revision-documentacion-2026-10-27.md) | Nuevo documento de referencia |
