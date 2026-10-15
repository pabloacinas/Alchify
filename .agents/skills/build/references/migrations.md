# Migraciones de producción

Lee primero la sección de migraciones de
`docs/actualizar-backend` y usa literalmente sus valores vigentes.
La migración es global para la base compartida: se ejecuta una sola vez, nunca
por restaurante ni por servicio web.

## Ejecución

Desde `Restaurantes/RestaurantesBackend`:

1. Genera un tag inmutable `vyyyyMMdd-HHmmss` (puede compartir el tag de la
   release, pero la imagen se llama `alchify-migrate`).
2. Obtén el `connectionName` de la instancia Cloud SQL definida en la guía y
   exige un valor no vacío.
3. Construye `Dockerfile.migrate` y publica la imagen en Artifact Registry.
4. Despliega/actualiza el Job indicado por la guía con proyecto, región, cuenta
   de servicio, conexión Cloud SQL, variables, secretos, una tarea, paralelismo
   uno, cero reintentos y timeout de diez minutos.
5. Ejecuta el Job con `--wait`. No lances una segunda ejecución si el comando
   termina con estado desconocido: consulta primero la ejecución creada.

## Verificación

Exige que la ejecución más reciente termine correctamente y registra su nombre,
imagen y timestamps. Si falla, muestra el estado y recupera sus logs con
`gcloud run jobs executions logs read` (o el comando equivalente disponible),
sin desplegar después backends ni frontends.

No ejecutes Alembic localmente contra producción y no ejecutes bootstrap/seed:
la imagen vigente tiene como comando `alembic upgrade head`.
