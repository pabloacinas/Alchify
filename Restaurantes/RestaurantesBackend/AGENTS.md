# Backend instructions

Read `README.md` and the applicable root documents under `../../docs/` before changing backend behavior.

## Architecture invariants

- The runtime entry point is `alchify.telephony.server:app`. It combines health endpoints, management API routes, Twilio voice/media, WhatsApp and startup readiness.
- A Cloud Run service handles exactly one tenant fixed by `Config.RESTAURANT_ID`. Preserve tenant filters in ORM sessions, repositories, foreign keys, logs and external events.
- PostgreSQL is shared. Alembic is the only schema authority; runtime startup and seeds must not perform DDL.
- `Config.EXPECTED_SCHEMA_REVISION` must equal the current Alembic head. A mismatch intentionally makes `/health/ready` fail.
- Production restaurant resources come from Cloud Storage and the manifest stored in PostgreSQL. Changes become active on a new/restarted Cloud Run revision.
- Do not weaken Twilio signature validation, auth/JWT tenant checks, CORS, secret handling or readiness validation to make a test pass.

## Change rules

- For schema changes, add a new Alembic revision, update models and consumers, update `EXPECTED_SCHEMA_REVISION`, and test a clean upgrade. Do not edit an applied migration unless the task explicitly concerns unreleased history.
- Check direct SQL in `../../AlchifyAdministrador/src/server/` whenever billing, restaurant or admin tables change.
- Check `../../AlchifyAplicacion/Web` whenever auth, reservation, schedule, location, table, notification or response schemas change.
- Keep external effects mockable. Unit tests must not send Twilio messages, place calls, use production Cloud Storage or create paid Gemini sessions.
- Preserve the rule that plans and usage are informational; they do not block voice or messaging unless product requirements explicitly change.

## Verification

Run from this directory:

```powershell
python -m pytest -q
```

Tests requiring PostgreSQL use `TEST_DATABASE_URL`; its database name must contain `test` or `pytest`. For migration work, verify `alembic heads` and the relevant PostgreSQL migration tests. Do not use a production database for tests.

Production deployment is controlled by `../../.github/workflows/deploy-backend.yml`. Do not invoke `gcloud run deploy` or Alembic against production unless the user explicitly requests the documented manual recovery path.
