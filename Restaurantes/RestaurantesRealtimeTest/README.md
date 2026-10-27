# RestaurantesRealtimeTest

Simulador local que enfrenta un cliente autónomo `gemini-3.7-flash` con Alchi.
Al iniciar, permite elegir entre el modo de voz real (`gemini-live-2.5-flash-native-audio`)
y el chatbot de WhatsApp. La entrada hacia Live es texto; el audio de salida se
descarta y se analiza su transcripción.

La URL del restaurante se usa **solo para leer** horario, zonas y mesas. Todas
las reservas y pedidos de la simulación se crean en un PostgreSQL local separado. El
programa se niega a arrancar si la URL de la base no apunta a localhost o su
nombre no contiene `test`/`pytest`.

## Preparación

Desde PowerShell, en esta carpeta:

```powershell
Copy-Item .env.example .env
docker compose up -d
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
gcloud auth application-default login
```

Revisa `GCP_PROJECT_ID` en `.env`. El usuario de la aplicación indicado en el
menú necesita poder consultar `/api/v1/horario`, `/api/v1/ubicaciones` y
`/api/v1/mesas`. La contraseña y los tokens no se escriben en disco.

Si Cloud Run exige autenticación IAM antes de llegar al login de Alchify, abre
un proxy local y utiliza su URL como API del perfil:

```powershell
gcloud run services proxy NOMBRE_SERVICIO --project alchify --region europe-southwest1 --port 9090
```

## Ejecución

```powershell
python main.py
```

En el primer arranque crea un perfil con:

- Nombre e identificador del restaurante.
- URL de la API o del proxy local.
- Carpeta local de assets del restaurante, en la ruta elegida para el perfil.
  No asumir que una carpeta local coincide con el contexto publicado en GCS.

Elige `0` sesiones para ejecutar hasta pulsar `Ctrl+C`. Cada sesión tiene un
límite predeterminado de 12 turnos y 120 segundos. Los informes quedan en
`runs/<fecha-hora>/`:

- `sessions/session-NNNN.json`: conversación, tools y estados de BD.
- `issues.jsonl`: incidencias con evidencia.
- `summary.md`: resumen y consumo de tokens comunicado por Vertex.

Los hallazgos con `source=deterministic` son fallos comprobados. Los marcados
como `source=ai_observation` son observaciones cualitativas de un revisor nuevo
de Gemini y no se contabilizan como fallos confirmados.

## Base de datos y seguridad

El contenedor usa el puerto `55433` y la base `alchify_realtime_test`. Antes de
cada conversación se borran y reconstruyen **solo** los datos de esa base. SMS,
WhatsApp y transferencia se fuerzan a `false` antes de importar el backend.

En el modo WhatsApp se llama directamente al servicio real del chatbot con
mensajes y `MessageSid` simulados. Gemini, sesiones y reservas se ejecutan de
verdad contra PostgreSQL local, pero Twilio, SMS y los envíos WhatsApp permanecen
deshabilitados: no es una prueba E2E del transporte físico.

Los informes de WhatsApp incluyen por turno el `MessageSid`, intención, reserva
objetivo y fuente de selección. Los oráculos señalan como críticos un cambio de
objetivo durante un flujo, una selección ambigua, escrituras sin confirmación y
operaciones sobre otro teléfono. Antes de publicar cambios del chatbot, ejecuta
la suite y una sesión WhatsApp real; las regresiones cubren un comprobante
reciente, dos reservas activas y un cambio de hora que coincide con otra.

Para parar y eliminar también el volumen de pruebas:

```powershell
docker compose down -v
```

## Pruebas del simulador

```powershell
python -m pytest
```

Estas pruebas no consumen Vertex. Una ejecución real corta se realiza desde el
menú seleccionando una sola sesión.

## Pedidos

El runner de WhatsApp presenta localmente las respuestas de la outbox de pedidos,
marcando el resumen como presentado sin habilitar transportes externos. Para
escenarios de pedidos se debe preparar una carta en la base desechable y activar
las modalidades en ese entorno; los documentos no generan productos. Las pruebas
unitarias no requieren sesiones Gemini ni envíos Twilio.


Los defaults del cliente sintético pertenecen a `alchify_realtime_test/settings.py`,
no acreditan disponibilidad del modelo en el proyecto ni el modelo del backend
productivo. El reset de cada sesión elimina también la carta/pedidos locales;
preparar el catálogo del escenario después del reset. No se importa la carta real
ni se prueban automáticamente los Scheduler o plantillas de producción.
