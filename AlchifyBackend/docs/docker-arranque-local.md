# Arranque local con Docker después de reiniciar

Este procedimiento levanta PostgreSQL, aplica las migraciones y arranca el
backend. Los datos locales se conservan entre reinicios porque PostgreSQL usa
el volumen `postgres_data`.

## 1. Abrir Docker Desktop

Inicia Docker Desktop y espera a que indique que el motor está en ejecución.
Después abre PowerShell y sitúate en el directorio del backend:

```powershell
cd C:\Users\Usuario\Desktop\AsistenteIA\Restaurantes\AlchiBurger\AlchifyBackend
docker info
```

Si `docker info` devuelve datos del servidor, Docker está listo. Si falla,
espera a que Docker Desktop termine de arrancar.

## 2. Arrancar el servicio

```powershell
docker compose up -d
docker compose ps
```

Compose realiza esta secuencia automáticamente:

1. Arranca `postgres`.
2. Ejecuta `migrate` para aplicar Alembic y sincronizar la configuración de
   ubicaciones y mesas.
3. Arranca `backend` solo si `migrate` termina correctamente.

Es normal que `migrate` aparezca como `exited (0)`: es una tarea de un solo
uso, no un servicio que deba permanecer activo.

El backend queda disponible en `http://localhost:8080`.

## 3. Comprobar que está listo

```powershell
Invoke-WebRequest http://localhost:8080/health/live
Invoke-WebRequest http://localhost:8080/health/ready
```

Ambas peticiones deben devolver el estado `200`. La comprobación `ready`
también valida la conexión con PostgreSQL y que la revisión Alembic aplicada
sea la esperada.

Si no arranca o quieres ver el motivo:

```powershell
docker compose logs --tail=100 migrate
docker compose logs --tail=100 backend
docker compose logs --tail=100 postgres
```

Para seguir los logs en tiempo real, usa por ejemplo:

```powershell
docker compose logs -f backend
```

Pulsa `Ctrl+C` para dejar de ver los logs; el servicio seguirá ejecutándose.

## Detener y volver a arrancar

Para detener los contenedores conservando la base de datos:

```powershell
docker compose down
```

Para volver a iniciarlos:

```powershell
docker compose up -d
```

No uses `docker compose down -v` salvo que quieras eliminar deliberadamente
todos los datos locales de PostgreSQL y empezar desde una instalación limpia.

## Cuando cambie el código o la imagen

Después de cambios en el backend, recompila y reinicia los servicios:

```powershell
docker compose up -d --build
```

Después de incorporar una migración Alembic nueva, el mismo comando ejecuta
de nuevo `migrate` antes de levantar el backend.

## Credenciales para llamadas reales

El estado saludable del backend no comprueba Gemini ni Twilio. Para atender
llamadas reales, además de arrancar Compose debes disponer de las credenciales
de Google Cloud y Twilio configuradas conforme a la documentación del proyecto
(por ejemplo, `private_secrets.py`, que no se versiona), y exponer/configurar
el webhook de Twilio según corresponda. El arranque Docker por sí solo deja la
API y sus health checks disponibles en local.
