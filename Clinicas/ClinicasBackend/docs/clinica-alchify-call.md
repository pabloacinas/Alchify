# Primera llamada: Clínica Dental Alchify

La configuración local utiliza el contexto de Clínica Dental Alchify, una clínica
ficticia con identidad y políticas propias. El asistente atiende como parte de la
clínica y gestiona citas normalmente. Las citas se guardan en PostgreSQL local.

## Arranque

Desde `Clinicas/ClinicasBackend`, con Docker Desktop activo:

```powershell
.\scripts\start_clinica_alchify.ps1
```

El script construye las imágenes, migra la base de clínicas, crea el usuario
`clinica-alchify`, aplica `examples/clinica-alchify/clinic.json`, monta el contexto
y las credenciales Google ADC en solo lectura, verifica su renovación, inicia
ngrok y actualiza `TELEFONIA_PUBLIC_HOST`. No hace llamadas ni generaciones Gemini.
Usa `-NoBuild` en siguientes ejecuciones si no has cambiado código.

El equipo debe tener Python 3.11 y `python-dotenv` (incluido en `requirements.txt`),
Docker y ngrok autenticado. Estos requisitos y Google ADC ya estaban disponibles
en el equipo durante la preparación. Si ADC caduca, ejecuta
`gcloud auth application-default login` y vuelve a arrancar. No copies la credencial
de Google al repositorio ni al archivo `.env`.

Se generan archivos privados ignorados: `.env`, `compose.voice.private.yaml`,
`ngrok.voice.private.yml`, `ngrok.private.log` y `local-call.private.json`.
Este último muestra la URL concreta y el webhook, sin secretos. No publiques los
logs privados. Ngrok usa su configuración existente y el puerto local 4042; no
cambia el token guardado ni detiene otros túneles.

## Lo que debes configurar en Twilio

Para esta prueba se reutiliza el número de Alchiburger por indicación del usuario.
Sus credenciales de voz se han copiado desde Cloud Run al `.env` privado de clínicas;
el backend se ha recargado y el webhook firmado se ha verificado sin generar una
llamada ni abrir Gemini. Solo queda cambiar el webhook en Twilio. Mientras apunte
a clínicas, las llamadas a ese número serán atendidas por Clínica Dental Alchify.

1. Abre la configuración de Voice del número de Alchiburger, en Ireland/IE1.
2. Las siguientes claves ya están configuradas en el `.env` privado. Si necesitas
   sustituirlas en el futuro, deben corresponder a la región de Voice:

   ```dotenv
   TWILIO_ACCOUNT_SID=<Account SID de la cuenta de pruebas>
   TWILIO_AUTH_TOKEN=<Auth Token de la región de Voice, IE1 en este perfil>
   TWILIO_VOICE_ACCOUNT_SID=<Account SID; puede quedar vacío si es el mismo>
   TWILIO_VOICE_API_KEY_SID=<API key de IE1>
   TWILIO_VOICE_API_KEY_SECRET=<secreto de esa API key>
   ```

   La firma entrante usa el Auth Token, no el secreto de la API key. Las claves
   regionales permiten las operaciones REST de voz; no cambies IE1/Dublín por
   tener una clave creada en US1. En el perfil inicial los SMS, WhatsApp y
   transferencias están desactivados: no necesitas remitentes ni plantillas para
   esta primera llamada. No uses como destino de transferencia el teléfono del
   un centro externo: para probar esa función configura tu propio teléfono.
3. Ejecuta de nuevo ` .\scripts\start_clinica_alchify.ps1 -NoBuild` para que el
   contenedor lea los secretos. El script conserva los valores que has rellenado.
4. En la configuración de Voice del número de pruebas, selecciona **Webhook**
   para **A call comes in**, pega el `voice_webhook` mostrado por el script
   (`https://<host-ngrok>/voice`) y selecciona **HTTP POST**. Guarda los cambios.
   No pongas `/docs` ni `/media` como webhook. El backend devuelve el TwiML que
   conecta automáticamente con `wss://<host-ngrok>/media`.
5. Llama a ese número desde tu móvil. Si la cuenta de Twilio tiene restricciones
   de prueba, utiliza un llamante autorizado en esa cuenta.

Mantén `TWILIO_VALIDATE_SIGNATURES=true`. Sin token, el webhook devuelve 503;
una firma incorrecta devuelve 403. No se abre Gemini antes de autenticar el
webhook o el WebSocket. Tras un cambio de URL de ngrok vuelve a ejecutar el script
y actualiza el webhook del número. Mantén el equipo, Docker y ngrok encendidos
durante la llamada.

Documentación de referencia de Twilio:
[firmas de webhooks](https://www.twilio.com/docs/usage/webhooks/webhooks-faq),
[credenciales y regiones](https://www.twilio.com/docs/global-infrastructure/understanding-edge-locations)
y [tokens regionales](https://static0.twilio.com/docs/twilio-cli/general-usage/regional).

## Conversación de prueba

- «¿Dónde está la clínica? ¿Cuál es el horario? ¿Hacéis endodoncias?»
- «¿Cuánto cuesta un implante?» Debe explicar que no tiene un precio confirmado.
- «Quiero una cita para el próximo lunes por la mañana». Debe consultar
  huecos, pedir nombre y teléfono si hace falta, resumir y esperar tu confirmación.
- Acepta la propuesta y comprueba que confirma la cita con los datos correctos.
- Pide cambiarla y después cancelarla. Con varias citas deberá pedir el código.
- Pregunta por sábados: debe indicar que la clínica cierra. Para seguros y
  condiciones no incluidas en el contexto, debe remitir a recepción.

El horario configurado es lunes a viernes 10:00–14:00 y 16:00–21:00. Las citas duran
30 minutos. No hay excepciones de festivos cargadas inicialmente. No se envían comprobantes en el
perfil inicial. La llamada y Gemini sí pueden generar consumo cuando tú llames.

## API, contexto y diagnóstico

- API: http://localhost:8082/docs; readiness: http://localhost:8082/health/ready.
- Usuario: `clinica-alchify`. La contraseña es `INITIAL_APP_PASSWORD` del `.env`
  privado. En Swagger, usa `POST /api/v1/auth/login` con `client_type=native`;
  autoriza con el `access_token` y consulta `/api/v1/citas`, `/documentos` e historial.
- Los seis recursos están en `examples/clinica-alchify/assets/`. Después de
  editarlos, ejecuta el script para recalcular SHA-256 y recargar el backend.
- Logs: `docker compose -f compose.yaml -f compose.voice.private.yaml logs --tail 100 backend`.
  `LOG_CALL_CONTENT=false` evita imprimir contenido conversacional adicional;
  el historial de texto sigue el comportamiento configurable del backend y
  se guarda en la base de clínicas. No se graba audio.
- `403` al llamar: revisa el Auth Token de la región y la URL exacta del webhook.
  `503` en `/voice`: falta el token o el servicio no está listo.
  Un error de autenticación Google exige renovar ADC; un rechazo de Vertex
  puede requerir permisos o disponibilidad del modelo en el proyecto.

Para parar solo la API: `docker compose -f compose.yaml -f compose.voice.private.yaml stop backend`.
El túnel de clínicas puede cerrarse sin tocar otros túneles con
`Invoke-RestMethod -Method Delete http://127.0.0.1:4042/api/tunnels/command_line`.
La base y las citas se conservan en el volumen local. No uses `down -v` si quieres
conservar las pruebas.
