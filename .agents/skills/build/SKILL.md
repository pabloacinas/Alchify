---
name: build
description: Publica este repositorio Alchify en producción mediante commit y push, Cloud Run o el Job de migraciones. Los frontends se despliegan automáticamente en Vercel tras el push. Úsala cuando el usuario invoque /build o $build, con los modos backend, backend por restaurante y migrate.
---

# Build de producción de Alchify

Ejecuta el flujo solicitado de principio a fin. Una invocación explícita autoriza
los commits, el push y los despliegues de producción que correspondan al modo;
no vuelvas a pedir confirmación por esos pasos.

## Sintaxis

| Invocación | Resultado |
|---|---|
| `/build` | Publica Git, aplica migraciones si cambiaron, actualiza todos los backends y despliega los frontends afectados. |
| `/build backend` | Publica Git y actualiza todos los servicios backend existentes en Cloud Run. |
| `/build backend <restaurante>` | Publica Git y actualiza solo el servicio Cloud Run de ese restaurante. |
| `/build migrate` | Publica Git y aplica las migraciones con el Job de Cloud Run. |

Acepta también la sintaxis `$build`. Ante cualquier otro argumento, muestra esta
tabla y no cambies estado.

## Reglas comunes

1. Trabaja desde la raíz obtenida con `git rev-parse --show-toplevel`, nunca desde
   una ruta asumida. Usa PowerShell para los ejemplos del repositorio.
2. Lee `AlchifyBackend/docs/actualizar-backend` antes de cualquier operación de
   Cloud Run. Ese documento es la fuente de verdad para proyecto, región,
   registro, Job, cuenta de servicio, Cloud SQL, variables y secretos. Si cambió
   respecto a estas referencias, sigue el documento.
3. Comprueba antes de mutar que existen las herramientas necesarias, que sus
   sesiones están autenticadas y que Docker responde. Verifica Vercel solo para
   los frontends que vayan a desplegarse.
4. Exige la rama `main`. Ejecuta `git fetch origin main` y detente si la rama
   local está por detrás o ha divergido; no hagas rebase, merge, force-push ni
   reescribas historia como parte de esta skill.
5. Conserva antes del commit la lista de archivos de la release: diferencias
   entre `origin/main` y el árbol de trabajo, incluyendo archivos sin seguimiento
   no ignorados. Esta lista decide si aplican migraciones y Vercel en `/build`.
6. Si hay cambios, ejecuta `git add -A`, revisa el diff staged y detente si
   aparece un secreto o artefacto local (`.env`, `.vercel`, claves privadas,
   tokens o credenciales). Genera un único mensaje de commit convencional y
   conciso a partir del cambio real. Si no hay cambios, no crees un commit vacío.
7. Ejecuta `git push origin main` incluso si solo había commits locales. Detente
   ante cualquier error; no reintentes automáticamente una mutación fallida.
8. No alteres variables, secretos, IAM, escalado ni configuración de servicios
   existentes salvo los campos que la guía de despliegue define expresamente.
9. Muestra avances breves durante las operaciones largas y termina con commit,
   imagen/tag, migración, servicios/revisiones, URLs Vercel y verificaciones.

## Enrutamiento

### `/build`

Después del preflight y antes de publicar Git, ejecuta las comprobaciones locales
disponibles de cada frontend afectado. Luego:

1. publica Git;
2. si la lista de release incluye `AlchifyBackend/alembic/`,
   `AlchifyBackend/alembic.ini`, `AlchifyBackend/Dockerfile.migrate` o
   `AlchifyBackend/requirements-migration.txt`, sigue
   [migrations.md](references/migrations.md) y exige éxito;
3. sigue [backend.md](references/backend.md) para todos los servicios elegibles;
4. no ejecutes `npx vercel`, `vercel deploy` ni ningún despliegue CLI de
   Vercel. Los tres proyectos Vercel están integrados con Git y el `git push
   origin main` inicia sus despliegues de producción automáticamente;
5. si cambió `AlchifyWeb/**`, espera y verifica el deployment automático del
   proyecto `alchify-web` correspondiente al commit publicado;
6. si cambió `AlchifyAplicacion/**`, espera y verifica el deployment automático
   del proyecto `alchify-aplicacion` correspondiente al commit publicado;
7. si cambió `AlchifyAdministrador/**`, espera y verifica el deployment
   automático del proyecto `alchify-administrador` correspondiente al commit
   publicado.

Para `AlchifyWeb`, usa sus scripts `lint` y `build` como preflight. Para
`AlchifyAplicacion/Web`, usa `lint`, `typecheck`, `test` y `export:web`. Para
`AlchifyAdministrador`, usa `lint`, `typecheck`, `test` y `build`. No despliegues
nada si una comprobación falla. Si el usuario pide explícitamente republicar todo
sin cambios, no crees un commit vacío ni uses la CLI de Vercel: indícale que debe
usar **Redeploy** desde el dashboard de los proyectos que quiera reconstruir.

### Vercel en este monorepo

Vercel despliega los frontends mediante la integración Git, nunca mediante la
CLI en esta skill. Sus Root Directory de proyecto son:

| Proyecto | Root Directory |
|---|---|
| `alchify-web` | `AlchifyWeb` |
| `alchify-aplicacion` | `AlchifyAplicacion/Web` |
| `alchify-administrador` | `AlchifyAdministrador` |

Tras `git push origin main`, espera a que Vercel cree el deployment automático
del commit publicado para cada frontend afectado. Consulta su estado mediante
la integración/API de Vercel o herramientas de inspección de solo lectura; no
ejecutes `npx vercel --prod`. Considera terminado cada frontend solo cuando su
deployment esté `Ready` y su URL de producción responda correctamente.

### `/build backend [restaurante]`

Publica Git y después sigue [backend.md](references/backend.md). No aplica
migraciones implícitamente. Si la release contiene una migración, avisa de ello
antes de desplegar y vuelve a recordarlo en el resumen.

### `/build migrate`

Publica Git y después sigue [migrations.md](references/migrations.md). No
despliega servicios web ni proyectos Vercel.

## Fallos

Detente en el primer fallo y conserva todo lo que ya haya terminado. Explica la
fase exacta, el último recurso confirmado y el comando seguro para inspeccionar
o reanudar. Nunca presentes un despliegue parcial como completo.
