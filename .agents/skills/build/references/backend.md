# Backend en Cloud Run

Lee primero `docs/actualizar-backend` y adopta sus valores
vigentes. Actualmente se espera el proyecto `alchify`, la región
`europe-southwest1` y el repositorio Artifact Registry `alchify`.

## Preflight y selección

1. Desde `Restaurantes/RestaurantesBackend`, configura el proyecto y autentica Docker contra el
   registro indicado por la guía.
2. Consulta los servicios con `gcloud run services list --format=json` para el
   proyecto y región configurados.
3. Considera backend elegible únicamente un servicio incluido en la lista
   `$Deployments` de `docs/actualizar-backend`, cuyo contenedor principal use
   una imagen del repositorio
   `<region>-docker.pkg.dev/<project>/<repository>/alchify-backend`.
   El servicio genérico legado `alchify-backend` está retirado y debe ignorarse
   aunque use esa imagen. Esto evita sobrescribir por accidente otros servicios
   de Cloud Run o recrear el backend legado.
4. En modo global, despliega todos los elegibles de esa lista. Si no hay
   ninguno, detente y muestra la lista observada.
5. Con `<restaurante>`, normaliza el texto a minúsculas, sin tildes y con grupos
   no alfanuméricos convertidos a guiones. Resuelve primero `alchify-<slug>` y,
   si no coincide, busca una coincidencia única por sufijo entre los elegibles.
   Ante cero o varias coincidencias, no construyas ni despliegues: muestra los
   nombres válidos para que el usuario concrete.

## Imagen y despliegue

Genera un tag inmutable `vyyyyMMdd-HHmmss`. Construye una sola vez:

```powershell
docker build -f Dockerfile -t "${Registry}/alchify-backend:$Tag" .
docker push "${Registry}/alchify-backend:$Tag"
```

Despliega esa misma imagen secuencialmente en cada servicio seleccionado con
`gcloud run deploy`, pasando únicamente proyecto, región e imagen. Esto conserva
la configuración particular del restaurante. Si un servicio falla, detente sin
continuar con los restantes.

## Verificación

Para cada servicio desplegado:

- describe el servicio y exige que `latestReadyRevisionName` coincida con
  `latestCreatedRevisionName` y que la condición Ready sea verdadera;
- comprueba que la revisión lista referencia la imagen/tag recién publicado;
- obtiene `status.url` y consulta `/health/live` y `/health/ready` con timeout
  acotado;
- registra nombre, revisión y URL para el resumen.

Un health check fallido convierte el resultado en despliegue parcial/fallido,
aunque Cloud Run haya aceptado la revisión.
