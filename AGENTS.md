# Alchify repository instructions

These instructions apply to the complete repository and must be followed regardless of the selected model or provider. Read the nearest nested `AGENTS.md` as well before editing a component.

## Start every task with evidence

- Inspect the target component, its `README.md`, its manifest and the relevant files under `docs/` before proposing or changing code.
- Do not infer architecture, environment variables, API contracts or deployment behavior from model memory. Verify them in the repository.
- Check `git status --short` before editing. Preserve unrelated user changes and generated files.
- Trace a change across callers, persistence, external services and deployment configuration. A locally correct edit is not complete if it breaks another component.
- Prefer focused changes. Do not refactor unrelated code while fixing a feature or bug.

## Repository map

| Path | Responsibility | Runtime / deployment |
| --- | --- | --- |
| `Restaurantes/RestaurantesBackend/` | Multi-restaurant FastAPI backend, reservations, menu and orders, auth, billing, Twilio voice/SMS/WhatsApp and Gemini Live | One Cloud Run service per restaurant; shared PostgreSQL; shared image |
| `Clinicas/ClinicasBackend/` | Independent clinics FastAPI backend, single-agenda appointments and copied shared infrastructure | Local Docker; separate clinics image and logical PostgreSQL database; Cloud Run deployment prepared |
| `AlchifyAdministrador/` | Internal plans, subscriptions, usage and audit panel | Next.js on Vercel; server-only direct access to Cloud SQL |
| `AlchifyAplicacion/Web/` | Expo universal client for restaurant staff | Web export/Vercel now; Android and iOS prepared through Expo/EAS |
| `AlchifyWeb/` | Public marketing and demonstration site | Next.js on Vercel |
| `AlchifyMCP/` | Local OAuth MCP server with Playwright, repository files and shell tools | Docker locally; optional ngrok or Cloudflare tunnel; not a cloud production service |
| `Restaurantes/RestaurantesRealtimeTest/` | Isolated Gemini Live and WhatsApp simulator | Local Python application with a disposable PostgreSQL test database |
| `AlchifyVideoStudio/` | Campaign, TTS, video generation and Remotion rendering pipeline | Local/CI; paid providers disabled by default |
| `docs/` | Cross-service architecture, operations, onboarding and deployment source material | Documentation |

`AlchifyMCP/`, `AlchifyVideoStudio/` and `AlchifyNegocio/` are historical/optional references: these packages are not versioned in this checkout, even if an old workflow mentions them. Do not assume their commands can run. Root-level experimental assets are not production entry points unless their own documentation says otherwise. Confirm their role before modifying them.

Current documentation starts at `docs/README.md`; architecture, schema and verification references are `docs/arquitectura.md`, `docs/modelo-de-datos.md` and `docs/pruebas.md`. Order policies come only from `ORDERS_*` environment variables; unlike reservation policy overrides, the database does not override them. The structured menu requires both `activo` and `disponible_para_pedidos` for order admission.

## System contracts

- `Restaurantes/RestaurantesBackend/alembic/` is the only authority for the restaurant PostgreSQL schema. `Clinicas/ClinicasBackend/alembic/` independently owns the clinics database schema. Applications must not create or alter production tables at runtime.
- `Restaurantes/RestaurantesBackend/alchify/config.py::Config.EXPECTED_SCHEMA_REVISION` must match the Alembic head after every schema migration.
- Backend tenant identity comes from the Cloud Run revision's `RESTAURANT_ID`; never accept or trust a public request parameter as tenant identity.
- Each restaurant has a Cloud Run service and asset bucket, while services share PostgreSQL and the backend image. Preserve `restaurant_id` filtering and composite integrity constraints.
- `AlchifyAdministrador` reads and writes the same PostgreSQL schema. Backend migrations must be compatible with its SQL and deployed before the panel when schema changes are involved.
- `AlchifyAplicacion/Web` routes staff logins to restaurant-specific backend URLs. Backend API or auth changes require checking this client, CORS and cookie behavior.
- Twilio webhooks, Gemini Live, Cloud Storage resources, Secret Manager, Cloud SQL, Vercel and push notification configuration are external contracts. Verify configuration code and documentation before changing them.

## Source-of-truth reading order

1. The nearest `AGENTS.md` and component `README.md`.
2. Executable code, manifests, migrations and workflows.
3. Current operational docs: `docs/build.md`, `docs/multi-restaurant.md`, `docs/database-operations.md`, `docs/cloud-run.md` and `docs/alta-nuevo-cliente.md` as applicable.
4. Historical `PLAN_*` files only for background. If a plan conflicts with current code or workflows, current executable state wins.

## Implementation workflow

1. Restate the affected components and contracts from inspected evidence.
2. For non-trivial work, keep a concrete plan with implementation and verification steps. Re-check it when new evidence contradicts an assumption.
3. Implement the smallest coherent change, including migrations, configuration, documentation and consumers when the contract changes.
4. Run the narrowest relevant checks first, then the component's normal quality suite.
5. Review the final diff for secrets, accidental generated output, tenant leaks, missing migration updates and deployment-order changes.
6. Report what changed, the checks actually run, checks not run and any remaining operational action.

## Clinics isolation

- Clinics never imports the restaurant package or connects to its logical database. A service fixes `CLINIC_ID`; requests cannot choose it.
- Clinics has its own Alembic head and `EXPECTED_SCHEMA_REVISION`. Preserve the same no-runtime-DDL rule.
- The manual clinics workflow must not target restaurant services, migration jobs, buckets or database users. No production or paid-provider action without an explicit request.

## Verification matrix

- Clinics: from `Clinicas/ClinicasBackend`, run `python -m pytest -q` with a disposable local `TEST_DATABASE_URL` whose database name contains `test` or `pytest`. Build both Docker images when changing runtime or migration dependencies.
- Backend: from `Restaurantes/RestaurantesBackend`, run `python -m pytest -q`. PostgreSQL tests require `TEST_DATABASE_URL` whose database name contains `test` or `pytest`.
- Administrator: from `AlchifyAdministrador`, run `npm run lint`, `npm run typecheck`, `npm test` and `npm run build` when relevant.
- Staff application: from `AlchifyAplicacion/Web`, run `npm run lint`, `npm run typecheck`, `npm test` and `npm run export:web` when relevant.
- Public web: from `AlchifyWeb`, run `npm run lint` and `npm run build` when relevant.
- MCP: from `AlchifyMCP`, run `npm run build`; run integration or OAuth tests when their behavior changes.
- Video Studio: run its Python tests with `STUDIO_ALLOW_PAID=0`, plus `npm run typecheck` for web changes. Never enable paid generation merely to verify a code change.
- Realtime simulator: run `python -m pytest`; real sessions are explicit integration tests and may consume external services.

Do not claim a check passed unless its command completed successfully.

## Deployment and safety

- Do not deploy, push, rotate secrets, modify production data or trigger paid external services unless the user explicitly requests it.
- Normal backend publication is the GitHub workflow `.github/workflows/deploy-backend.yml`; normal frontend publication is the Vercel Git integration described in `docs/build.md`.
- Deployment order for schema changes is migration job, backend readiness, dependent frontends/admin, then end-to-end checks. Never run Alembic from a web service.
- Never commit `.env` files, credentials, service-account JSON, database dumps containing user data or generated access tokens. Read `.env.example` for names and contracts.
- Use test databases for destructive database tests. Do not point tests, cleanup scripts or simulators at production.

## OpenCode model independence

- These repository rules and the prompts under `.opencode/prompts/` are the shared behavior layer; they must not mention or depend on a particular model.
- Model choice remains manual. Do not add `model` or `small_model` to `opencode.json` and do not pin a model inside the `plan` or `build` agents.
- Every custom provider model needs truthful positive `limit.context` and `limit.output` metadata so OpenCode can manage compaction. When adding a model, verify its current provider limits rather than copying marketing claims blindly.
- Use capable models for cross-service implementation and verification. Faster models are appropriate for bounded searches or mechanical work, but the workflow and validation requirements never change.
