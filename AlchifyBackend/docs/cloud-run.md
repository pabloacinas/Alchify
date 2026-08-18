# Preparación para Cloud Run y Cloud SQL

Este documento describe el despliegue futuro. No crea recursos cloud ni
reemplaza la migración local validada con Docker Compose.

## Separar migración y servicio

La imagen `backend` solo sirve FastAPI/Uvicorn. No ejecuta Alembic al arrancar.
La imagen `migrate` contiene Alembic y ejecuta:

```powershell
alembic upgrade head
python -m alchify.database.seed
```

En CI/CD o en un Cloud Run Job, el paso de migración debe ejecutarse una vez
contra Cloud SQL antes de cambiar el tráfico a la nueva revisión. El servicio
web solo recibe tráfico después de que el Job termine correctamente.

La URL se inyecta como secreto o variable de entorno; nunca se guarda en la
imagen. `DATABASE_URL` debe usar el hostname o socket de Cloud SQL elegido para
el entorno, no `localhost` ni una ruta de Windows.

## Cloud SQL, conexión y permisos

La opción preferida es desplegar Cloud Run y Cloud SQL en la misma región
(`europe-southwest1` como región prevista) y usar la integración de Cloud SQL
de Cloud Run. La cuenta de servicio de runtime necesita únicamente el rol
`roles/cloudsql.client`; la cuenta que ejecuta la migración debe además tener
los permisos de base de datos necesarios para aplicar DDL y seed.

Si se necesita control explícito de conexiones, puede usarse el Cloud SQL
Python Connector con `psycopg`. En ese caso el conector debe crear la conexión
desde la cuenta de servicio de la revisión y el pool debe seguir siendo corto.
No se deben combinar a medias un socket local y una URL TCP: cada entorno debe
documentar una única forma de conexión.

Secret Manager debe proporcionar `DATABASE_URL` y las credenciales de Gemini y
Twilio. Los secretos no deben entrar en Git, argumentos de build, Dockerfile,
logs ni `docker history`.

## Límites iniciales de Cloud Run

Cada instancia mantiene su propio pool. Con la configuración inicial:

```text
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=2
máximo de conexiones por instancia = 7
```

El límite inicial de instancias debe calcularse para permanecer por debajo del
límite de conexiones de Cloud SQL, dejando margen para el Job de migración y
administración. Durante las pruebas de coste se recomienda `min-instances=0`.
El valor se puede aumentar solo después de medir cold start y llamadas reales.

El endpoint `/media` es WebSocket y requiere un timeout de Cloud Run compatible
con la duración máxima de la llamada. El servicio usa `PORT` y escucha en
`0.0.0.0`; no depende de una zona horaria del sistema operativo.

## Readiness y compatibilidad de esquema

`/health/live` solo demuestra que el proceso responde. `/health/ready` comprueba
PostgreSQL y que `alembic_version` coincide con la revisión que la imagen
declara conocer. Por tanto, una revisión web con código nuevo y esquema viejo
no se declara lista.

El orden de despliegue es:

1. construir y escanear la imagen;
2. ejecutar el Cloud Run Job de migración;
3. desplegar la revisión web con `DATABASE_URL` y secretos;
4. esperar readiness;
5. cambiar tráfico gradualmente.

## Filesystem y operación

La imagen no escribe en el directorio de aplicación. Puede ejecutarse con
filesystem de solo lectura y `/tmp` como único directorio escribible si alguna
dependencia lo necesita. Las cachés Markdown necesarias se incluyen en la
imagen; no se regeneran durante el arranque normal.

Las copias de seguridad, point-in-time recovery y alta disponibilidad de Cloud
SQL son decisiones de infraestructura posteriores. Deben configurarse antes
de producción y probarse con una restauración controlada.
