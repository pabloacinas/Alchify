# Cloud Run multi-restaurante

Se construye una imagen runtime y se reutiliza por digest en todos los
restaurantes. Alembic se ejecuta una sola vez mediante un Job separado.

```powershell
$ProjectId = "alchify"
$Region = "europe-southwest1"
$Repository = "alchify"
$Tag = "v$(Get-Date -Format 'yyyyMMdd-HHmmss')"
$Registry = "${Region}-docker.pkg.dev/$ProjectId/$Repository"
$Image = "${Registry}/alchify-backend:$Tag"

docker build -f Dockerfile -t $Image .
docker push $Image
$Digest = gcloud artifacts docker images describe $Image --format="value(image_summary.digest)"
$RuntimeImage = "${Registry}/alchify-backend@$Digest"
```

## Migración global

El Job usa un rol PostgreSQL administrativo, Cloud SQL Client y el secreto de
base de datos. `Dockerfile.migrate` ejecuta exclusivamente `alembic upgrade head`.

```powershell
docker build -f Dockerfile.migrate -t "${Registry}/alchify-migrate:$Tag" .
docker push "${Registry}/alchify-migrate:$Tag"
gcloud run jobs update alchify-migrate `
  --image="${Registry}/alchify-migrate:$Tag" `
  --region=$Region
gcloud run jobs execute alchify-migrate --region=$Region --wait
```

## Servicio por restaurante

```powershell
$RestaurantId = "alchi-burger"
$Service = "alchify-$RestaurantId"
$Bucket = "alchify-$RestaurantId-assets"
$DbUser = "alchify_" + $RestaurantId.Replace("-", "_")

gcloud run deploy $Service `
  --image=$RuntimeImage `
  --region=$Region `
  --service-account="$Service@$ProjectId.iam.gserviceaccount.com" `
  --add-cloudsql-instances=$ConnectionName `
  --update-env-vars="APP_ENV=production,RESTAURANT_ID=$RestaurantId,RESTAURANT_ASSETS_BUCKET=$Bucket,DB_NAME=alchify,DB_USER=$DbUser,INSTANCE_CONNECTION_NAME=$ConnectionName,AUTH_COOKIE_SECURE=true,TWILIO_VALIDATE_SIGNATURES=true" `
  --update-secrets="DB_PASSWORD=${Service}-db-password:1,APP_JWT_SECRET=${Service}-jwt:1,INTERNAL_DISPATCH_SECRET=${Service}-dispatch:1,TWILIO_AUTH_TOKEN=${Service}-twilio-token:1"
```

Usar una cuenta de servicio y usuario PostgreSQL por restaurante. Conceder
Storage Object Viewer solo sobre su bucket y Secret Accessor solo sobre sus
secretos. No configurar `GOOGLE_APPLICATION_CREDENTIALS` en Cloud Run.

`TWILIO_VALIDATE_SIGNATURES` vale `true` por defecto en producción, pero puede
establecerse explícitamente a `false` para desbloquear una integración mientras
se corrige la URL pública de Twilio. Con ese valor los webhooks no autentican su
origen y deben tratarse como una excepción temporal.

Después del despliegue comprobar `/health/live`, `/health/ready`, login, una
reserva y una llamada real antes de migrar todo el tráfico.

Consulta [multi-restaurant.md](multi-restaurant.md) para onboarding y rollback.
