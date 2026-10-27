# Cloud Run con coste mínimo

La arquitectura y los comandos base están en [cloud-run.md](cloud-run.md).

Para reducir coste sin romper el aislamiento:

- Mantener `min-instances=0` si la latencia de arranque es aceptable.
- Limitar `max-instances` y ajustar `DB_POOL_SIZE`/`DB_MAX_OVERFLOW` para que la
  suma de todos los servicios no agote conexiones de Cloud SQL.
- Reutilizar el mismo digest de imagen; no construir imágenes por restaurante.
- Mantener un único Job de Alembic y un bucket por restaurante.
- Medir arranque, conexiones, CPU y latencia antes de reducir recursos.

El dispatcher periódico evita perder recuperación entre operaciones, pero puede
producir invocaciones/arranques incluso sin tráfico de clientes. Medir ese coste
junto con la fiabilidad; no eliminarlo por confundirlo con conciliación económica.
