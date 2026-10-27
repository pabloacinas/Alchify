# Plan: transferencia de llamada a un camarero (persona real)

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

Objetivo: cuando el cliente pida hablar con una persona real, Alchi se despide brevemente y
Twilio redirige la llamada en curso a un número de teléfono configurable (móvil del local /
camarero), sin cortar la llamada del cliente.

---

## 1. Cómo está montado hoy (hallazgos del repo)

- **Un solo servicio FastAPI**: [Restaurantes/RestaurantesBackend/alchify/telephony/server.py](../Restaurantes/RestaurantesBackend/alchify/telephony/server.py)
  arranca con `uvicorn alchify.telephony.server:app --workers 1` desde el
  [Dockerfile](../Restaurantes/RestaurantesBackend/Dockerfile), puerto 8080, expuesto por ngrok en local
  (`ngrok http 8080`) y por Cloud Run en producción.
- **Flujo de voz**: Twilio → `POST /voice` devuelve TwiML
  `<Connect><Stream url="wss://host/media"><Parameter name="telefono" .../></Stream></Connect>`
  ([`_twiml_stream`](../Restaurantes/RestaurantesBackend/alchify/telephony/server.py#L165)) → WebSocket `/media` →
  [`gestionar_media_live`](../Restaurantes/RestaurantesBackend/alchify/telephony/live.py#L513) →
  `ControladorTelefoniaLive` puentea audio μ-law 8 kHz ↔ Gemini Live.
- **Fin de llamada actual**: cuando una herramienta tiene éxito se marca `_cuelgue_pendiente`,
  se envía la despedida, se emite un `mark` a Twilio, y al confirmarlo Twilio se ejecuta
  [`_colgar()`](../Restaurantes/RestaurantesBackend/alchify/telephony/live.py#L373): `activo = False` → el bucle
  del WebSocket termina → `ws.close()` → al cerrarse el `<Stream>`, como no hay más verbos
  TwiML tras `</Connect>`, Twilio cuelga. **Este mecanismo de "mark + cierre controlado" es
  exactamente el que hay que reutilizar para transferir.**
- **Herramientas del modelo**: declaradas en
  [Restaurantes/RestaurantesBackend/alchify/voice/live/tools.py](../Restaurantes/RestaurantesBackend/alchify/voice/live/tools.py)
  (`obtener_herramientas_live`) y ejecutadas en `ejecutar_herramienta_live`; el resultado pasa
  por [`_on_tool_response`](../Restaurantes/RestaurantesBackend/alchify/telephony/live.py#L378).
- **Twilio ya está integrado** vía `twilio.rest.Client` para WhatsApp/SMS
  ([messaging/whatsapp.py](../Restaurantes/RestaurantesBackend/alchify/messaging/whatsapp.py)); las credenciales
  (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`) llegan por `private_secrets.py` a
  [Config](../Restaurantes/RestaurantesBackend/alchify/config.py). La misma cuenta sirve para la API de Voice.
- **Historial**: tabla `llamadas` con `CHECK estado IN ('en_curso','completada','error','abandonada')`
  ([models.py](../Restaurantes/RestaurantesBackend/alchify/database/models.py#L237)) y
  `Config.EXPECTED_SCHEMA_REVISION = "90ef90e754b8"` validado en `/health/ready`.

---

## 2. Decisión técnica: cómo se transfiere

### Opción A (recomendada) — Redirección REST del call en curso
Al confirmar la despedida, el backend llama a
`client.calls(call_sid).update(twiml="<Response><Dial …><Number>+34…</Number></Dial></Response>")`.
Twilio corta el `<Stream>` y ejecuta el nuevo TwiML sobre la misma llamada.

- Pros: una sola pieza, independiente del cierre del WebSocket, funciona con varias instancias
  de Cloud Run (la llamada REST es saliente), permite `<Say>` previo y `action` de fallback.
- Contras: requiere `CallSid` en el controlador y una llamada de red extra (~200 ms, se hace en
  `asyncio.to_thread` para no bloquear el bucle de audio).

### Opción B (alternativa sin REST) — Verbo posterior al `<Connect>`
`/voice` devolvería `<Connect><Stream/></Connect><Redirect>/voice/post-stream</Redirect>`, y
`/voice/post-stream` decidiría `<Dial>` o `<Hangup/>` según un flag guardado por `CallSid`.

- Pros: sin credenciales de Voice ni salida a la API de Twilio.
- Contras: hace falta estado compartido por `CallSid` (memoria no vale con multi-instancia →
  columna en `llamadas`), y cambia el TwiML de **todas** las llamadas.

**Plan: implementar A**, dejando B documentada como fallback.

---

## 3. Cambios propuestos

### 3.1 Configuración
En [alchify/config.py](../Restaurantes/RestaurantesBackend/alchify/config.py), bloque nuevo "TRANSFERENCIA A HUMANO":

| Variable | Default | Uso |
|---|---|---|
| `TRANSFER_TO_HUMAN_ENABLED` | `false` | Interruptor global; si está off la herramienta no se declara al modelo |
| `TRANSFER_PHONE_NUMBER` | `""` | Destino en E.164 (`+34…`); se valida con `_normalizar_telefono` |
| `TRANSFER_CALLER_ID` | `TWILIO_VOICE_FROM_NUMBER` | Número Twilio que verá el camarero (no se puede usar el del cliente sin verificar) |
| `TRANSFER_TIMEOUT_SECONDS` | `25` | `timeout` del `<Dial>` |
| `TRANSFER_ANNOUNCEMENT` | frase por defecto | Lo que se dice antes de marcar |

- Añadir esas mismas claves al servicio `backend` de [compose.yaml](../Restaurantes/RestaurantesBackend/compose.yaml)
  (con `${VAR:-default}`) y a la definición de Cloud Run
  ([docs/cloud-run.md](cloud-run.md)). No son secretos: env normal.
- `TWILIO_VOICE_FROM_NUMBER` se añade a `private_secrets.py` junto al resto de Twilio.

### 3.2 Propagar el `CallSid`
- En `_twiml_stream` (server.py) añadir `<Parameter name="callSid" value="{call_sid}"/>` con el
  `CallSid` del formulario del webhook `/voice`.
- En `gestionar_media_live`, leer `start.callSid` (Twilio ya lo envía en el evento `start`) y,
  como respaldo, `customParameters.callSid`; pasarlo al `ControladorTelefoniaLive`.
- Escapar los valores de los `<Parameter>` con `xml.sax.saxutils.escape` (hoy se interpolan en
  crudo; el teléfono viene de Twilio, pero conviene sanearlo).

### 3.3 Nueva herramienta del modelo
En `obtener_herramientas_live` (tools.py), declarar `transferir_a_camarero` **solo si**
`TRANSFER_TO_HUMAN_ENABLED` y hay número configurado:

```
name: "transferir_a_camarero"
description: "Transfiere la llamada a un camarero real del local. Úsala SOLO si el cliente
  pide explícitamente hablar con una persona/humano/camarero/encargado, o si su petición no
  puede resolverse con las demás herramientas (quejas, pedidos especiales, eventos, objetos
  perdidos). Antes de invocarla NO prometas nada; el sistema anuncia el traspaso."
parameters: { motivo: string (resumen breve), confirmado_por_cliente: boolean }
```

`ejecutar_herramienta_live` devuelve solo la *intención* (no hace la transferencia):
- Si no está habilitada o falta número → `{"exito": false, "razon": "…", "mensaje_cliente":
  "Ahora mismo no puedo pasarte con nadie; puedo ayudarte yo o llamar al local en horario X"}`.
- Si procede → `{"exito": true, "accion": "transferir", "mensaje_cliente": "Te paso con un
  compañero del restaurante, no cuelgues."}`.
- Opcional: comprobar horario con `restaurant/schedule.py` para no transferir con el local cerrado.

### 3.4 Máquina de estados de cierre (live.py)
Generalizar el cierre actual en lugar de duplicarlo:

- Sustituir el booleano implícito por `self._accion_final in {None, "colgar", "transferir"}`.
- En `_on_tool_response`, si `function_call.name == "transferir_a_camarero"` y `exito` →
  `self._accion_final = "transferir"`, `_cuelgue_pendiente = True`, `_esperando_despedida = True`
  (así se reutiliza todo el flujo de "emitir audio final + `mark` + esperar confirmación").
- En `_colgar()` (renombrar conceptualmente a `_finalizar()`): si `_accion_final == "transferir"`
  llamar a `await asyncio.to_thread(redirigir_llamada, call_sid, ...)`; si falla, log de error y
  colgar como hoy (nunca dejar la llamada colgada a medias).
- Estado de historial: `"transferida"` en vez de `"completada"`.
- Ojo con el barge-in: hoy `_on_interrupted` cuelga inmediatamente si el cliente habla durante la
  despedida. Con `_accion_final == "transferir"` debe **transferir**, no colgar.
- `_forzar_cuelgue` (timeout de 30 s esperando el `mark`) debe respetar también la acción final.

### 3.5 Nuevo módulo `alchify/telephony/transfer.py`
Aísla la dependencia de Twilio y es fácil de testear con dobles:

```python
def construir_twiml_transferencia(numero, caller_id, timeout, anuncio, action_url) -> str
def redirigir_llamada(call_sid, *, numero, ...) -> bool   # client.calls(sid).update(twiml=...)
```

TwiML generado (con `answerOnBridge` para que el cliente oiga el tono de llamada):

```xml
<Response>
  <Say language="es-ES">Te paso con el restaurante, un momento.</Say>
  <Dial answerOnBridge="true" callerId="+34XXXXXXXXX" timeout="25" action="/voice/transfer-status" method="POST">
    <Number>+34YYYYYYYYY</Number>
  </Dial>
</Response>
```

### 3.6 Webhook de resultado `/voice/transfer-status` (server.py)
Twilio lo invoca con `DialCallStatus` (`completed`, `no-answer`, `busy`, `failed`).
- Si no fue `completed`: devolver TwiML con `<Say>` de disculpa ("no hemos podido localizar a
  ningún compañero…") + `<Hangup/>`, y opcionalmente notificar por WhatsApp al local (ya existe
  `messaging/whatsapp.py`) con el teléfono del cliente para devolver la llamada.
- Si fue `completed`: `<Hangup/>`.
- Registrar el desenlace en el historial de la llamada.
- **Seguridad**: este endpoint y `/voice` deberían validar la firma `X-Twilio-Signature`
  (`twilio.request_validator.RequestValidator`). Hoy `/voice` y `/whatsapp/reply` son públicos y
  sin validar — merece la pena añadirlo en el mismo lote (deuda de seguridad existente).

### 3.7 Prompt
En [core/prompts.py](../Restaurantes/RestaurantesBackend/alchify/core/prompts.py) / bloque de instrucciones de
`live.py`, añadir regla: cuándo usar `transferir_a_camarero`, que **no** debe ofrecerla
proactivamente para gestiones que sí sabe hacer (reservar, modificar, cancelar, carta, horarios),
que no prometa la transferencia antes de invocarla y que, si la herramienta devuelve error,
explique la alternativa sin insistir.

### 3.8 Base de datos e historial
- Nueva migración Alembic (`…_call_transfer.py`) que:
  - amplía el CHECK a `('en_curso','completada','error','abandonada','transferida')`;
  - añade `transferida_a` (String, nullable) y `call_sid` (String, nullable + índice) a `llamadas`
    — `call_sid` es útil para correlacionar con la consola de Twilio y con `/voice/transfer-status`.
- Actualizar `Config.EXPECTED_SCHEMA_REVISION` a la nueva revisión (si no, `/health/ready` deja
  el contenedor en unhealthy) y `models.py`.
- `ConversationAuditService`: aceptar el estado `transferida` y guardar `transferida_a`.

### 3.9 Despliegue Docker / Twilio
- `compose.yaml`: nuevas env vars en `backend`. Rebuild: `docker compose up -d --build backend`
  (los cambios en `alchify/` se copian en la imagen, no hay bind mount de código en producción;
  revisar `compose.override.yaml` para el modo local).
- Si cambia la revisión de Alembic, el servicio `migrate` la aplica antes de arrancar `backend`.
- **Consola de Twilio**:
  - Voice → el webhook `A CALL COMES IN` sigue apuntando a `https://<ngrok|cloudrun>/voice`
    (sin cambios).
  - Verificar que el número Twilio tiene permisos de *Voice → Outbound* hacia España
    (Geo Permissions) — si no, el `<Dial>` fallará con error 21215.
  - El número destino no necesita estar verificado (se usa `callerId` propio de Twilio).
  - Coste: la llamada transferida es una llamada saliente adicional facturada por minuto.

### 3.10 Pruebas
- Unit: `construir_twiml_transferencia` (XML esperado, escapado, timeout, callerId).
- Unit: `ejecutar_herramienta_live("transferir_a_camarero", …)` con flag on/off y sin número.
- Async: extender [tests/test_telefonia_live.py](../Restaurantes/RestaurantesBackend/tests/test_telefonia_live.py)
  (ya tiene dobles del controlador) con: `mark` recibido + `_accion_final == "transferir"` →
  se invoca el redirector y el historial queda `transferida`; barge-in durante la despedida →
  transfiere en vez de colgar; fallo del redirector → cuelga y estado `error`.
- E2E manual con ngrok: llamar y decir "quiero hablar con un camarero"; comprobar que suena el
  móvil configurado, que el cliente oye el tono, y el caso de no contestar.
- Añadir el escenario a [tests/guion_pruebas_e2e.md](../Restaurantes/RestaurantesBackend/tests/guion_pruebas_e2e.md).

---

## 4. Orden de ejecución sugerido

1. Config + env vars (compose, docs) y `transfer.py` con sus tests unitarios.
2. Propagación de `CallSid` (server.py + live.py).
3. Migración Alembic + `EXPECTED_SCHEMA_REVISION` + historial.
4. Herramienta `transferir_a_camarero` + reglas de prompt.
5. Máquina de estados `_accion_final` en `live.py` + tests async.
6. Webhook `/voice/transfer-status` + validación de firma Twilio.
7. Rebuild Docker y prueba E2E con ngrok.

## 5. Riesgos a vigilar

- **Cortar audio antes de tiempo**: si se redirige sin esperar el `mark`, el cliente no oye la
  despedida. Hay que ir siempre por el flujo existente de `mark`.
- **Transferencias no deseadas**: el modelo puede abusar de la herramienta; mitigar con
  descripción restrictiva + `confirmado_por_cliente` + revisión de logs de las primeras llamadas.
- **Bucle**: si `TRANSFER_PHONE_NUMBER` fuera el propio número Twilio, la llamada volvería al bot.
  Validar en el arranque que destino ≠ número de entrada.
- **Bloqueo del event loop**: `twilio.rest` es síncrono → siempre `asyncio.to_thread`.
- **Multi-instancia en Cloud Run**: el webhook `/voice/transfer-status` puede caer en otra
  instancia; por eso el estado va a la BD, no a memoria.
