# Validación de la migración PostgreSQL

> **Resultado histórico, no suite vigente.** Conserva el entorno y recuentos de
> aquella intervención. El Job de migración actual ejecuta solo Alembic; bootstrap
> y seed son independientes. Para comprobar el código actual usar
> [pruebas](../../../docs/pruebas.md) y [esquema](../../../docs/modelo-de-datos.md).

## Baseline actualizado

- Python: `3.11.5`.
- Docker: `29.7.2`.
- Docker Compose: `v5.4.0`.
- Rama: `feature/postgresql-migration`.
- PostgreSQL local: servicio Compose `postgres`, versión `16-alpine`, estado `healthy` y puerto `5432` publicado.

Los secretos locales (`.env` y `private_secrets.py`) están ignorados por Git. El contexto Docker de la imagen de migraciones también los excluye mediante `.dockerignore`.

## Verificaciones realizadas

- `docker compose config --quiet`: correcto.
- `docker compose --profile migrate build migrate`: correcto.
- `docker compose --profile migrate run --rm migrate`: correcto; aplica Alembic y el seed idempotente en PostgreSQL local.
- Instalación limpia del stack: `docker compose down -v` eliminó únicamente `alchifybackend_postgres_data`; `docker compose build --no-cache backend migrate` y `docker compose up -d` terminaron correctamente.
- En la instalación limpia, `postgres` quedó healthy, `migrate` terminó con código 0 y `backend` quedó healthy.
- `GET /health/live` y `GET /health/ready`: `{"status":"ok"}` y `{"status":"ready"}`.
- CRUD real ejecutado desde el contenedor `backend`: crear, consultar por código de seis dígitos, modificar y cancelar; la reserva cancelada deja de estar activa.
- Reinicio de `backend`: una reserva creada antes del reinicio siguió consultable después.
- Dos contenedores independientes sobre una sola mesa: exactamente uno confirmó y el otro devolvió `sin_disponibilidad`.
- Recuperación: readiness respondió `503` con PostgreSQL detenido y volvió a `200 {"status":"ready"}` al restaurarlo, sin reconstruir imágenes.
- Readiness también verifica que `alembic_version` sea `2c0c4e9f6d1a`; una revisión `stale` se rechaza.
- La imagen backend arrancó con `PORT=8091` y filesystem de solo lectura con `/tmp` temporal; readiness respondió `200`.
- Checkout limpio del commit `978c646`: `docker build --no-cache` correcto; import sin Marker, usuario efectivo `alchify`, sin secretos ni SQLite en la imagen.
- `docker history --no-trunc` de la imagen limpia no contiene credenciales, URLs de base de datos ni secretos.
- `alembic current` y `alembic heads`: `2c0c4e9f6d1a (head)`.
- `alembic check`: sin operaciones pendientes.
- PostgreSQL tiene `btree_gist`, la restricción EXCLUDE `uq_mesas_sin_solapamiento` y los defaults de `mesas.activa` y `reservas.estado`.
- Ejecutar el seed dos veces conserva exactamente 2 ubicaciones y 15 mesas.
- Suite completa con base de pruebas PostgreSQL en contenedor: `105 passed, 6 skipped`.
- Runner local (`scripts/run_local_tests.py`) con `TEST_DATABASE_URL`: `102 passed, 6 skipped`.

Los tests omitidos requieren explícitamente Gemini u otros servicios externos; no cuentan como validación local de la migración.

## Estado del plan

Los hitos 1 a 10 están implementados y el Hito 11 queda cerrado: no existen artefactos runtime del motor local anterior, la persistencia usa exclusivamente PostgreSQL y la preparación Cloud Run/Cloud SQL está documentada sin crear infraestructura. El Hito 9 queda validado de extremo a extremo: instalación limpia, migración/seed, health checks, CRUD, reinicio, carrera entre contenedores y recuperación de PostgreSQL. Las suites de persistencia e integración usan `TEST_DATABASE_URL`, `tests/conftest.py` y PostgreSQL real. Las pruebas puramente unitarias no requieren base; las de persistencia requieren la base exclusiva de tests. Sólo las pruebas Gemini/servicios externos permanecen marcadas explícitamente.

Antes de cerrar el Hito 5 se cubrió el reintento de colisión de códigos de seis dígitos: el código comunicado por los canales coincide con el que queda persistido.

## Siguiente hito

1. La migración queda cerrada en el commit `978c646`; el siguiente trabajo puede ser despliegue o el plan de API, según se decida por separado.
2. Mantener fuera de alcance el plan de API durante esta migración; no se añadieron rutas funcionales nuevas.
