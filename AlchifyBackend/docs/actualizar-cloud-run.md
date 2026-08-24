#Actualizar backend
cd C:\Users\Usuario\Desktop\AsistenteIA\Restaurantes\AlchiBurger\AlchifyBackend

$ProjectId = "alchify"
$Region = "europe-southwest1"
$Repository = "alchify"
$Service = "alchify-alchi-burger"
$RestaurantId = "alchi-burger"
$MigrationJob = "alchify-migrate"
$Tag = "v$(Get-Date -Format 'yyyyMMdd-HHmmss')"
$Registry = "${Region}-docker.pkg.dev/$ProjectId/$Repository"

gcloud config set project $ProjectId

docker build -f Dockerfile -t "${Registry}/alchify-backend:$Tag" .
docker push "${Registry}/alchify-backend:$Tag"

gcloud run deploy $Service `
  --image="${Registry}/alchify-backend:$Tag" `
  --update-env-vars="RESTAURANT_ID=$RestaurantId,RESTAURANT_ASSETS_BUCKET=alchify-${RestaurantId}-assets" `
  --region=$Region

#Actualizar base de datos y aplicar migracion
docker build -f Dockerfile.migrate -t "${Registry}/alchify-migrate:$Tag" .
docker push "${Registry}/alchify-migrate:$Tag"

gcloud run jobs deploy $MigrationJob `
  --image="${Registry}/alchify-migrate:$Tag" `
  --region=$Region

gcloud run jobs execute $MigrationJob --region=$Region --wait


#Verificar
$ServiceUrl = gcloud run services describe $Service `
  --region=$Region `
  --format="value(status.url)"

Invoke-RestMethod "$ServiceUrl/health/live"
Invoke-RestMethod "$ServiceUrl/health/ready"
gcloud run services logs read $Service --region=$Region --limit=100
