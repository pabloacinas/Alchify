# Publicacion remota de Alchify

La publicacion habitual usa las integraciones Git del repositorio:

- `.github/workflows/deploy-backend.yml` construye y despliega el backend en
  Google Cloud desde GitHub Actions;
- Vercel publica automaticamente los frontends conectados al repositorio.

No hace falta Docker Desktop, `gcloud` ni una sesion local de Vercel para una
publicacion normal.

## Despliegue automatico

Un push a `main` que cambie `Restaurantes/RestaurantesBackend/**` inicia el workflow backend. La
ejecucion:

1. instala Python 3.11 y ejecuta `python -m pytest -q`;
2. se autentica en Google Cloud mediante Workload Identity Federation;
3. construye una imagen `alchify-backend` etiquetada con el SHA del commit y la
   publica en Artifact Registry;
4. si cambiaron Alembic, `alembic.ini`, `Dockerfile.migrate` o
   `requirements-migration.txt`, construye la imagen de migracion y ejecuta una
   vez el Job global `alchify-migrate-economics`;
5. despliega secuencialmente la misma imagen en:
   - `alchify-alchi-burger`;
   - `alchify-caprichos-oviedo`;
   - `alchify-caprichos-salinas`.
   - `alchify-la-chalana`, después de completar su alta vacía.
6. exige revision lista y respuestas correctas de `/health/live` y
   `/health/ready`.

La migracion siempre termina antes de actualizar los servicios. Un fallo
detiene las fases posteriores. El grupo de concurrencia impide que dos
publicaciones backend se ejecuten simultaneamente.

## Ejecucion manual

En GitHub abre **Actions**, selecciona **Deploy backend to Cloud Run** y pulsa
**Run workflow**. Los destinos disponibles son:

| Destino | Resultado |
|---|---|
| `all` | Redespliega los servicios activos; omite La Chalana mientras conserve el marcador de alta pendiente. |
| `alchi-burger` | Redespliega solo Alchi Burger. |
| `caprichos-oviedo` | Redespliega solo Caprichos Oviedo. |
| `caprichos-salinas` | Redespliega solo Caprichos Salinas. |
| `la-chalana` | Redespliega solo La Chalana; exige completar y activar su configuración primero. |
| `migrate-only` | Ejecuta solo el Job global; exige `run_migrations=true`. |

La Chalana se creó sin ubicaciones, horarios ni recursos, con
`restaurantes.active=false` y la anotación de revisión
`alchify.co/onboarding=pending`. El destino `all` consulta únicamente ese
marcador para omitir el alta incompleta; no omite servicios por fallos de salud.
Al completar los campos, activar el restaurante y usar **Guardar y desplegar**
desde el administrador, se retira el marcador. Las publicaciones posteriores
incluyen La Chalana y exigen la misma verificación de salud que al resto.

La misma operacion puede iniciarse con GitHub CLI:

```bash
gh workflow run deploy-backend.yml --ref main -f target=all -f run_migrations=false
gh workflow run deploy-backend.yml --ref main -f target=caprichos-salinas -f run_migrations=false
gh workflow run deploy-backend.yml --ref main -f target=migrate-only -f run_migrations=true
```

## Variables de GitHub

El workflow usa estas variables del repositorio:

| Variable | Proposito |
|---|---|
| `GCP_PROJECT_ID` | Proyecto de Google Cloud. |
| `GCP_REGION` | Region de Cloud Run y Artifact Registry. |
| `GCP_SERVICE_ACCOUNT` | Cuenta de despliegue impersonada por GitHub. |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | Proveedor OIDC autorizado. |

No se guarda una clave JSON de Google Cloud en GitHub. El proveedor solo admite
el repositorio configurado y la rama `main`.

## Frontends

Los proyectos Vercel siguen la rama `main` mediante su integracion Git:

| Proyecto | Root Directory |
|---|---|
| `alchify-web` | `AlchifyWeb` |
| `alchify-aplicacion` | `AlchifyAplicacion/Web` |
| `alchify-administrador` | `AlchifyAdministrador` |

## Skill `build`

La invocacion `$build` o `/build` prepara el commit, hace push y espera las
ejecuciones remotas correspondientes. No construye imagenes ni ejecuta
despliegues Cloud Run localmente mientras exista el workflow.

`docs/actualizar-backend` queda como referencia de recuperacion manual. No debe
usarse junto con una ejecucion activa de GitHub Actions porque produciria dos
despliegues concurrentes fuera del control de concurrencia del workflow.
