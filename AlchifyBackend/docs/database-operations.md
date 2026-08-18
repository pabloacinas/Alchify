# Operaciones de esquema y configuración física

Alembic es la única autoridad para crear o cambiar el esquema PostgreSQL.
El servicio web no ejecuta DDL al arrancar y el seed solo sincroniza de forma
idempotente la configuración versionada de `restaurant/config.py`.

## Instalación y migración

```powershell
alembic upgrade head
python -m alchify.database.seed
```

En Compose y CI/CD estos comandos se ejecutan mediante la imagen `migrate`.
No se debe ejecutar el Job de migración una vez por cada réplica web.

## Cambios futuros de mesas y ubicaciones

- Cambios de nombre o altas de mesas se revisan en `restaurant/config.py` y se
  aplican mediante el seed idempotente.
- Cambios estructurales, eliminación de ubicaciones, cambios de constraints o
  transformaciones que afecten datos se implementan como una nueva revisión
  Alembic revisada y reversible cuando sea posible.
- El seed no elimina mesas ni ubicaciones existentes, para no romper el
  historial de reservas. Una baja funcional se representa mediante `activa` o
  una migración explícita con revisión operativa.
- Antes de producción se ejecuta la migración en una base restaurada o de
  staging y se verifica `alembic current == alembic heads`.

No existe una ruta SQLite ni una migración de datos histórica. Una base nueva
se crea desde cero con Alembic y la configuración física del restaurante.
