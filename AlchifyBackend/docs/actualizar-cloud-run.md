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

## Mismo backend para varios restaurantes

Construye y sube una única imagen; despliega ese mismo digest en cada servicio
con su identidad fija. Repite este bloque para los tres servicios, cambiando
solo los tres valores de la lista, nunca la imagen ni el código:

```powershell
$Deployments = @(
  @{ Service = "alchify-alchi-burger"; RestaurantId = "alchi-burger"; Bucket = "alchify-alchi-burger-assets" },
  @{ Service = "alchify-caprichos-oviedo"; RestaurantId = "caprichos-oviedo"; Bucket = "alchify-caprichos-oviedo-assets" },
  @{ Service = "alchify-caprichos-salinas"; RestaurantId = "caprichos-salinas"; Bucket = "alchify-caprichos-salinas-assets" }
)

foreach ($Target in $Deployments) {
  gcloud run deploy $Target.Service `
    --image="${Registry}/alchify-backend:$Tag" `
    --update-env-vars="RESTAURANT_ID=$($Target.RestaurantId),RESTAURANT_ASSETS_BUCKET=$($Target.Bucket)" `
    --region=$Region
}
```

Primero ejecuta el bloque con un único servicio y sin mover tráfico de la
revisión anterior. Verifica una llamada de reserva, después promueve esa
revisión y continúa con los demás. Los recursos en cada bucket no necesitan
cambiar para este ajuste: las reglas nuevas se inyectan desde el núcleo común.

## Flujo Live de reservas

La revisión `c4d5e6f7a8b9` debe estar aplicada antes de desplegar la imagen:
crea el outbox `message_deliveries` para SMS/WhatsApp. El flujo de propuestas
es el único flujo Live soportado; no requiere una variable de activación.

```powershell
gcloud run services update alchify-caprichos-oviedo `
  --region=$Region
```

Realiza llamadas de creación, modificación, cancelación, repetición del
teléfono y corrección de datos. Revisa en logs los eventos
`[LIVE][RESERVA]` y `[LIVE][AUDIO]`, además de los estados `pending`,
`retry`, `sent` y `dead` de `message_deliveries`.
