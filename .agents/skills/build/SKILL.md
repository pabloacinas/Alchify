---
name: build
description: Publica Alchify en produccion mediante GitHub Actions y las integraciones Git de Vercel. Usala con /build o $build para publicar todo, el backend, un restaurante o migraciones.
---

# Build de produccion de Alchify

Una invocacion explicita autoriza los commits, el push y los despliegues de
produccion correspondientes. El backend y las migraciones se ejecutan mediante
`.github/workflows/deploy-backend.yml`; no construyas imagenes ni ejecutes
`gcloud run deploy` localmente cuando ese workflow exista.

## Sintaxis

| Invocacion | Resultado |
|---|---|
| `/build` | Publica Git. Los cambios backend despliegan todos los servicios y las migraciones detectadas; Vercel publica los frontends afectados. |
| `/build backend` | Publica cambios backend o, con `main` ya publicada, lanza manualmente todos los backends. |
| `/build backend <restaurante>` | Redespliega en remoto el backend actual de `main` solo en el restaurante indicado. |
| `/build migrate` | Lanza en remoto exclusivamente el Job global de migraciones. |
| `/build apk` | Valida y compila la APK Android de producción, la publica en Vercel Blob, actualiza su página de descarga y publica Git/Vercel. |

Acepta tambien `$build`. Ante argumentos distintos, muestra la tabla y no
cambies estado.

## Publicar la APK Android

Para `/build apk` o `$build apk`:

1. Desde `AlchifyAplicacion/Web`, ejecuta `npm install`, `npm run typecheck`,
   `npm test`, `npm run lint` y `npm run build:android:apk`.
2. El último comando debe terminar la compilación EAS, descargar la APK más
   reciente en `AlchifyAplicacion/Web/builds`, subirla al Blob público conectado
   a `alchify-web` y actualizar `AlchifyWeb/src/data/android-release.json`.
3. Comprueba que la URL nueva responde, que el SHA-256 del archivo local coincide
   con el manifiesto y que `AlchifyWeb` supera `npm run lint` y `npm run build`.
4. Continúa con **Publicar Git** y verifica el deployment `alchify-web` en Vercel.

No añadas la APK a Git: el binario vive en Vercel Blob y Git solo conserva sus
metadatos. La ruta canónica de Blob se sobrescribe en cada publicación, por lo
que solo se conserva la APK activa. Detente si EAS, la subida a Blob o
cualquiera de las comprobaciones falla; no publiques un manifiesto que apunte a
una versión no verificada.

## Publicar Git

1. Trabaja desde la raiz obtenida con `git rev-parse --show-toplevel` y exige la
   rama `main`.
2. Ejecuta `git fetch origin main` y deten la operacion si la rama local esta por
   detras o ha divergido. No hagas rebase, merge, force-push ni reescribas
   historia.
3. Conserva la lista de archivos de la release, incluyendo archivos nuevos no
   ignorados. Esta lista determina los despliegues que se esperan tras el push.
4. Antes del commit, ejecuta las comprobaciones disponibles de cada frontend
   afectado. Las pruebas backend se ejecutan dentro de GitHub Actions antes de
   obtener credenciales de Google Cloud.
5. Si hay cambios, usa `git add -A`, revisa el diff staged y deten la operacion
   si aparecen `.env`, `.vercel`, claves privadas, tokens o credenciales. Crea
   un solo commit convencional y conciso. No crees commits vacios.
6. Ejecuta `git push origin main`, incluso si solo habia commits locales.

Un push a `main` que cambie `Restaurantes/RestaurantesBackend/**` activa automaticamente el
workflow remoto con `target=active`: Alchi Burger, Caprichos Oviedo y Caprichos
Salinas. No incluye La Chalana ni Artesa Ferrol. Si cambia Alembic o sus archivos de
imagen/dependencias, el workflow ejecuta primero la migracion global. El push
activa tambien las integraciones Git de Vercel para los frontends afectados.

## Ejecuciones manuales

Usa `workflow_dispatch` sobre `main` cuando no exista un cambio backend que
active el workflow automaticamente:

```bash
gh workflow run deploy-backend.yml --ref main -f target=all -f run_migrations=false
gh workflow run deploy-backend.yml --ref main -f target=caprichos-oviedo -f run_migrations=false
gh workflow run deploy-backend.yml --ref main -f target=migrate-only -f run_migrations=true
```

Los destinos validos son `active`, `all`, `alchi-burger`, `caprichos-oviedo`,
`caprichos-salinas`, `artesa-ferrol` y `migrate-only`. `all` omite Artesa Ferrol
mientras conserve la anotacion `alchify.co/onboarding=pending`; el administrador
la retira al completar y desplegar su configuracion activa. El destino individual
exige esa configuracion completa. Una publicacion que incluya cambios bajo
`Restaurantes/RestaurantesBackend/**` siempre despliega los tres backends activos; el modo de restaurante
individual sirve para redesplegar la version ya publicada en `main`.

Si `gh` no esta disponible, usa la integracion de GitHub para lanzar el mismo
workflow. No recurras a Docker o `gcloud` locales como sustituto silencioso.

## Verificacion

Espera el workflow relacionado con el commit o la ejecucion manual y exige
conclusion `success`. El propio workflow comprueba tests, publicacion de imagen,
Job de migracion cuando proceda, revision lista y `/health/live` y
`/health/ready` para cada servicio seleccionado.

Para Vercel, espera el deployment automatico asociado al commit y exige estado
`Ready` para cada frontend afectado:

| Proyecto | Directorio |
|---|---|
| `alchify-web` | `AlchifyWeb` |
| `alchify-aplicacion` | `AlchifyAplicacion/Web` |
| `alchify-administrador` | `AlchifyAdministrador` |

Detente ante el primer fallo. No reintentes automaticamente una migracion, un
push ni un despliegue cuyo resultado sea desconocido. El resumen final debe
incluir commit, ejecucion de GitHub Actions, imagen, migracion, servicios y
deployments Vercel que correspondan; nunca presentes un despliegue parcial como
completo.
