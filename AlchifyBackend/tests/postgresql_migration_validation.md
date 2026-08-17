# Validación de la migración PostgreSQL

## Baseline actualizado

- Python: `3.11.5`.
- Docker: `29.7.2`.
- Docker Compose: `v5.4.0`.
- Rama: `feature/postgresql-migration`.
- PostgreSQL local: servicio Compose `postgres`, versión `16-alpine`, estado `healthy` y puerto `5432` publicado.

Los secretos locales (`.env` y `private_secrets.py`) y las bases SQLite runtime están ignorados por Git. El contexto Docker de la imagen de migraciones también los excluye mediante `.dockerignore`.

## Verificaciones realizadas

- `docker compose config --quiet`: correcto.
- `docker compose --profile migrate build migrate`: correcto.
- `docker compose --profile migrate run --rm migrate`: correcto; aplica Alembic y el seed idempotente en PostgreSQL local.
- `alembic current` y `alembic heads`: `2c0c4e9f6d1a (head)`.
- `alembic check`: sin operaciones pendientes.
- PostgreSQL tiene `btree_gist`, la restricción EXCLUDE `uq_mesas_sin_solapamiento` y los defaults de `mesas.activa` y `reservas.estado`.
- Ejecutar el seed dos veces conserva exactamente 2 ubicaciones y 15 mesas.
- Suite completa con base de pruebas PostgreSQL tras el Hito 6: `104 passed, 6 skipped`.
- Runner local (`scripts/run_local_tests.py`) con `TEST_DATABASE_URL`: `102 passed, 6 skipped`.

Los tests omitidos requieren explícitamente Gemini u otros servicios externos; no cuentan como validación local de la migración.

## Estado del plan

Los hitos 1 a 5 están implementados de forma incremental y el Hito 6 queda completado: las suites de persistencia e integración usan `TEST_DATABASE_URL`, `tests/conftest.py` y PostgreSQL real. Las pruebas puramente unitarias no requieren base; las de persistencia requieren la base exclusiva de tests. Sólo la prueba Gemini Live externa permanece marcada explícitamente.

Antes de cerrar el Hito 5 se cubrió el reintento de colisión de códigos de seis dígitos: el código comunicado por los canales coincide con el que queda persistido.

## Próximas verificaciones obligatorias

1. No eliminar `DBManager`, `schema.sql` ni la compatibilidad temporal de configuración hasta el Hito 7.
2. No iniciar todavía el plan de API.
