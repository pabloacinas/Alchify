# Alchify

Monorepositorio del asistente conversacional y las herramientas de operación de Alchify. El backend es multi-restaurante: reutiliza una imagen y una base PostgreSQL compartida, pero ejecuta un servicio Cloud Run independiente por restaurante.

## Componentes

- `AlchifyBackend/`: FastAPI, reservas, autenticación, facturación informativa, Gemini Live y canales Twilio. Es la autoridad del esquema mediante Alembic.
- `AlchifyAdministrador/`: panel interno Next.js para planes, suscripciones, consumo y auditoría; accede a Cloud SQL únicamente desde servidor.
- `AlchifyAplicacion/Web/`: cliente Expo universal para el equipo de sala, publicado inicialmente como web y preparado para Android/iOS.
- `AlchifyWeb/`: web pública y demostraciones.
- `AlchifyMCP/`: servidor MCP local con OAuth, Playwright y herramientas restringidas al repositorio.
- `AlchifyRealtimeTest/`: simulador aislado para conversaciones Gemini Live y WhatsApp.
- `AlchifyVideoStudio/`: pipeline de campañas, TTS, vídeo y renderizado Remotion.
- `docs/`: arquitectura, operación, altas y despliegues comunes.

## Arquitectura y operación

Empieza por [AlchifyBackend/README.md](AlchifyBackend/README.md) para el runtime y por [docs/build.md](docs/build.md) para la publicación. Las reglas multi-restaurante están en [docs/multi-restaurant.md](docs/multi-restaurant.md), las operaciones de esquema en [docs/database-operations.md](docs/database-operations.md) y el alta de clientes en [docs/alta-nuevo-cliente.md](docs/alta-nuevo-cliente.md).

Los frontends conectados a Vercel siguen `main`. El backend se publica mediante `.github/workflows/deploy-backend.yml`: ejecuta pruebas, construye imágenes, aplica la migración global cuando corresponde y despliega secuencialmente los servicios Cloud Run.

Las instrucciones persistentes para agentes están en [AGENTS.md](AGENTS.md) y se especializan dentro de cada componente. La selección de modelo en OpenCode es manual; las reglas de planificación, implementación y verificación no dependen del proveedor elegido.
