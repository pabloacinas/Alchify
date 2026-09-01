# Publicación de Alchify con `build`

La skill `build` automatiza el flujo habitual de producción del repositorio:
commit, push, publicación de Vercel, construcción de imágenes Docker,
despliegue de Cloud Run y ejecución de migraciones.

La invocación nativa de skills de Codex es `$build`. También se admiten estas
formas cuando se envían como prompt:

| Comando | Acción |
| --- | --- |
| `/build` | Publica el backend completo, aplica migraciones detectadas y despliega los frontends que hayan cambiado. |
| `/build backend` | Construye una imagen backend y actualiza todos los servicios backend existentes en Cloud Run. |
| `/build backend` `<restaurante>` | Actualiza únicamente el servicio Cloud Run del restaurante indicado. |
| `/build migrate` | Construye y ejecuta el Job global de migraciones de PostgreSQL. |

## Antes de usarla

La terminal debe estar situada en este repositorio y la rama activa debe ser
`main`. También deben estar disponibles y autenticados:

- Git con permisos de push al remoto `origin`.
- `gcloud` con acceso al proyecto de producción.
- Docker Desktop o un daemon Docker accesible.
- `npx` y la sesión de Vercel cuando se publique un frontend.

La skill lee siempre
[`actualizar-backend`](actualizar-backend) antes de operar Cloud Run. Ese
archivo contiene los valores operativos de proyecto, región, Artifact Registry,
Job, Cloud SQL, cuentas de servicio y secretos.

## Qué ocurre en cada ejecución

1. Comprueba rama, remoto, herramientas, autenticación y estado de Docker.
2. Calcula los archivos de la release, incluyendo archivos nuevos no ignorados.
3. Ejecuta las comprobaciones locales del frontend afectado.
4. Añade los cambios, revisa el diff y crea un único commit si es necesario.
   Nunca incorpora archivos `.env`, `.vercel`, tokens, credenciales ni claves
   privadas.
5. Hace `git push origin main`.
6. Ejecuta únicamente las fases del modo elegido y verifica sus resultados.

No se hace `force-push`, rebase, merge automático ni commit vacío. Si el remoto
está por delante o ha divergido, la ejecución se detiene para resolverlo
manualmente.

## Frontends en Vercel

En `/build`, la publicación es condicional:

- Los cambios bajo `AlchifyWeb/` se publican desde `AlchifyWeb` en el proyecto
  `alchify-web`.
- Los cambios bajo `AlchifyAplicacion/` se publican desde
  `AlchifyAplicacion/Web` en el proyecto `alchify-aplicacion`.

Se ejecuta `npx vercel --prod --yes`. Si no cambió ninguno de esos directorios,
no se publica Vercel. Para republicar explícitamente ambos frontends hay que
indicarlo en la petición.

## Backend en Cloud Run

La skill lista dinámicamente los servicios de la región configurada y considera
backend elegible solo aquel cuya imagen actual pertenezca al repositorio
`.../alchify-backend`. Así no sobrescribe Jobs u otros servicios Cloud Run.

En modo global actualiza todos los elegibles. En modo restaurante normaliza el
nombre (minúsculas, sin tildes y con guiones) y lo resuelve contra el nombre del
servicio, por ejemplo:

```text
/build backend Alchi Burger  ->  alchify-alchi-burger
/build backend caprichos-oviedo -> alchify-caprichos-oviedo
```

Si no hay coincidencia única, muestra los servicios disponibles y no construye
ni despliega. La imagen se etiqueta con `vyyyyMMdd-HHmmss`, se publica una vez
en Artifact Registry y se reutiliza para todos los servicios seleccionados.
Cada servicio se comprueba mediante revisión lista y los endpoints
`/health/live` y `/health/ready`.

## Migraciones

`/build migrate` ejecuta una única migración contra la base PostgreSQL
compartida. Construye `Dockerfile.migrate`, publica `alchify-migrate`, actualiza
el Job indicado en [`actualizar-backend`](actualizar-backend) y espera a que
termine correctamente.

En `/build`, esta fase se activa si la release contiene cambios en:

- `AlchifyBackend/alembic/`
- `AlchifyBackend/alembic.ini`
- `AlchifyBackend/Dockerfile.migrate`
- `AlchifyBackend/requirements-migration.txt`

La migración se ejecuta antes de desplegar revisiones backend o web. Un fallo
del Job detiene el resto de la publicación. Las migraciones no se ejecutan una
vez por restaurante y no se ejecuta Alembic localmente contra producción.

## Fallos y reanudación

La skill se detiene ante el primer fallo y conserva lo que ya haya terminado.
El resumen distingue entre commit/push completado, imagen publicada, Job
ejecutado, servicios actualizados y frontends publicados. Antes de reintentar,
consulta el estado del recurso que falló; no se repite automáticamente una
operación cuyo resultado haya quedado desconocido.

Para el procedimiento manual completo de infraestructura consulta
[`cloud-run.md`](cloud-run.md). Para operaciones de esquema y la política de
Alembic consulta [`database-operations.md`](database-operations.md).
