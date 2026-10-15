# Administrator instructions

Read `README.md`, `docs/operacion.md`, the root `AGENTS.md` and the relevant backend migrations before editing this application.

## Architecture invariants

- This is an independent Next.js application. Database code must remain server-only in Server Components, Server Actions or `src/server/`; never expose SQL or Cloud SQL credentials to browser bundles.
- The panel uses the PostgreSQL schema owned by `../Restaurantes/RestaurantesBackend/alembic/`. Do not add runtime DDL or a second migration system here.
- Every mutation must validate input, run atomically and write the required before/after audit record. `admin_audit_log` is append-only for the application role.
- Preserve Argon2id password handling, login throttling/lockout, session-version invalidation and secure cookie settings.
- Destructive cascades must retain their snapshots and common `batch_id`; do not turn audited logical/history behavior into untracked deletes.
- Plans and usage are informational and do not enforce runtime blocking in the backend.

## Cross-service checks

- When SQL expectations change, inspect the Alembic head, backend models and `Config.EXPECTED_SCHEMA_REVISION` before changing this panel.
- A schema-dependent deployment must apply the backend migration first, verify backend readiness, and only then deploy this application.
- Production uses Vercel OIDC and Google Workload Identity Federation. Do not add service-account JSON keys or move database access into client code.

## Verification

Run from this directory:

```powershell
npm run lint
npm run typecheck
npm test
npm run build
```

Add or update tests for authorization, validation, transaction rollback, audit records and negative permissions when those paths change. Use a test database, never production data.
