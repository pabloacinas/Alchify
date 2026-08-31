# Piloto Terra Astur Avilés — modo `basic`

Este piloto atiende únicamente el local de Avilés y deja las decisiones de
capacidad en manos del encargado. No se crean mesas ni se consulta la
disponibilidad de Cover Manager/Bookline.

## Variable del servicio

En la revisión de Cloud Run del servicio que atienda Avilés, establece:

```powershell
$AvilesService = "REEMPLAZAR_CON_SERVICIO_TERRA_ASTUR_AVILES"
$Region = "europe-southwest1"

gcloud run services update $AvilesService `
  --region=$Region `
  --update-env-vars="ALCHIFY_MODE=basic"
```

Conserva `MESSAGE_CHANNEL` tal y como esté configurado actualmente (`sms`,
`whatsapp` o `none`). La aplicación seguirá avisando al encargado mediante
push y el cliente solo recibirá el resultado por el canal contratado.

## Cambio de vuelta a `complete`

Antes de ejecutar `ALCHIFY_MODE=complete`, comprueba que no quedan solicitudes
pendientes en `/api/v1/solicitudes`. El backend rechazará el arranque si existe
alguna para evitar perder decisiones manuales.
