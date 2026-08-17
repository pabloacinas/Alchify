# Estado de la migración PostgreSQL

- [x] Hito 0 — Baseline y protección del trabajo existente.
- [x] Hito 1 — PostgreSQL local reproducible.
  - [x] `compose.yaml`, `.env.example`, healthcheck y volumen local.
  - [x] Build y ejecución del perfil `migrate` verificadas.
- [x] Hito 2 — Dependencias y configuración de conexión.
  - [x] Engine único, pool configurable, sesiones con commit/rollback y `dispose_engine`.
  - [~] La compatibilidad SQLite de configuración se conserva temporalmente para las suites legacy; se eliminará en Hito 7.
- [x] Hito 3 — Esquema PostgreSQL y seed mediante Alembic.
  - [x] Alembic head, `btree_gist`, EXCLUDE, defaults y seed idempotente.
- [x] Hito 4 — Repositorio PostgreSQL y operaciones atómicas.
  - [x] Creación, consulta, modificación, cancelación y reintentos de colisión de códigos.
- [x] Hito 5 — Integración con conversación, Live y webhooks.
  - [x] Los canales usan el código definitivo devuelto por el repositorio.
- [x] Hito 6 — Migración de tests a PostgreSQL.
  - [x] Fixtures seguras con `TEST_DATABASE_URL` y pruebas iniciales PostgreSQL.
  - [x] Migrar las suites SQLite restantes y completar pruebas de concurrencia, rollback y restricciones.
- [ ] Hito 7 — Eliminación definitiva de SQLite (pendiente de liberar y eliminar tres archivos runtime bloqueados).
- [x] Hitos 8 al 11 — Imagen de producción, stack completo, Cloud Run y cierre.
