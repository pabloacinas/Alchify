# Investigación de llamadas del 1 de octubre de 2026

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

Investigación en lectura realizada esa noche sobre Google Cloud, PostgreSQL, Twilio y el repositorio. No se modificaron configuración, datos, tráfico ni despliegues de producción. No se hicieron llamadas ni se abrieron sesiones de Gemini para probar.

Este análisis describe el código y la configuración durante el incidente.
Las referencias a overrides y a Ajustes → Asistente corresponden a esa versión.
El 2 de octubre se autorizó su corrección: transferencia desactivada y destino
y Caller ID explícito vacíos en las tres sedes; overrides históricos eliminados
de las tres filas de restaurantes, con auditoría de la reparación. La nueva
implementación retira el editor y endpoint del asistente para personal, usa
solo el entorno administrado para voz/saludo/transferencia, valida esos campos
en el administrador y audita sus valores técnicos antes/después. También
añade diagnóstico estructurado, conserva los errores de prewarm en el historial
y evita pedir repetir una intervención inexistente durante la recuperación.
Estas medidas no acreditan la causa interna del rechazo de Google ni garantizan
la disponibilidad del proveedor; sigue pendiente una prueba telefónica completa.

## Conclusión

Se superpusieron tres problemas confirmados:

1. **La transferencia de Oviedo estaba desactivada por un ajuste persistido en PostgreSQL.** Al deshacer y guardar desde la aplicación, quedaron `assistant_transfer_enabled=false` y `assistant_transfer_phone=''`. Estos valores prevalecen sobre las variables de Cloud Run. Corregir el destino en el administrador no podía activarla.
2. **Gemini Live interrumpió siete llamadas con `1011 / Resource exhausted`.** Afectó a Oviedo, Salinas y Alchi Burger. Cinco terminaron en error después de agotar el único reintento. La aplicación cerró el stream y su webhook devolvió una orden de colgar; no había una salida hablada de emergencia.
3. **La recuperación de sesión y algunas decisiones del modelo empeoraron la experiencia.** Si Gemini fallaba antes del saludo, el código de recuperación pedía repetir «lo último» aunque el cliente no hubiera hablado. En otra llamada, el modelo interpretó «Perfecto» como una confirmación de reserva sin que existiera propuesta; el backend la rechazó.

La música puede contribuir a errores de reconocimiento y a la detección de turnos. **No explica los fallos explícitos de capacidad de Gemini ni la precedencia de configuración que bloqueaba la transferencia.**

## Alcance, relojes y fuentes

- Se consultaron las 18 filas de `llamadas` del día, con `log_crudo`, `log_real`, estados y métricas. Se contrastaron con las revisiones capturadas en `call_economics.runtime_snapshot`.
- Se leyeron 6.180 entradas de Cloud Logging entre las 15:30 UTC y el cierre de la consulta nocturna, de los tres servicios. La consulta no alcanzó el límite de 20.000 resultados.
- Se inspeccionaron las revisiones de hoy y sus predecesoras, el tráfico actual, los registros de auditoría de Cloud Run y las operaciones `cloud_run.environment_updated` del administrador.
- PostgreSQL se consultó con `default_transaction_read_only=on`, confirmado mediante `SHOW transaction_read_only`.
- Se consultaron cuotas de Vertex y se intentó contrastarlas con series históricas de Cloud Monitoring.
- Se recuperaron la llamada y los eventos de Twilio de Alchi Burger. Para Caprichos no se pudo recuperar el historial regional de Twilio con las credenciales declaradas en sus revisiones: US1 devolvió 404 e IE1 devolvió 401. Sus conversaciones y errores sí están disponibles en PostgreSQL y Cloud Logging.

Cloud Logging usa UTC. PostgreSQL devuelve estos instantes en `Europe/Madrid` (UTC+2 ese día). Las llamadas que encajan con las referencias **17:45 y 18:10** están a esas horas UTC, es decir, **19:45 y 20:10 en Asturias**. No aparece una llamada a las 17:45 locales. Se revisó el día completo para cubrir la discrepancia sin excluir llamadas.

La imagen utilizada en las llamadas tiene digest `sha256:b15bd2ee2e6df52672b06c2c9ecbc854b8957fde336bfc6eb684881a3e63c7b1`. Artifact Registry la vincula al commit `f2d18e37363555b1d1987b32f08141270244b34f`. No hay diferencias de ese commit a HEAD en backend, administrador o aplicación de personal. Las revisiones creadas durante la demostración reutilizaron esa misma imagen.

## Cronología de las llamadas

Los identificadores permiten abrir cada llamada en el administrador sin incluir teléfonos ni nombres de clientes en este informe. Las duraciones son las registradas por el backend; pueden incluir el tiempo de cierre y persistencia posterior al fin del stream.

| ID | Hora Asturias | UTC | Restaurante | Duración BD | Estado BD | Hallazgo |
| --- | --- | --- | --- | ---: | --- | --- |
| 286 | 14:55:53 | 12:55:53 | Oviedo | 12,6 s | abandonada | Saludo; sin gestión completada ni error de capacidad registrado. |
| 287 | 16:00:14 | 14:00:14 | Oviedo | 193,9 s | completada | Reserva creada; 15 turnos; sin `Resource exhausted`. |
| 288 | 16:03:54 | 14:03:54 | Salinas | 120,2 s | completada | Reserva creada; 9 turnos; sin `Resource exhausted`. |
| 289 | 16:38:56 | 14:38:56 | Alchi Burger | 91,3 s | completada | Reserva creada; 8 turnos; sin `Resource exhausted`. |
| 290 | 16:54:20 | 14:54:20 | Salinas | 95,3 s | abandonada | Peticiones de repetición y transcripciones problemáticas; sin fallo de capacidad registrado. |
| 291 | 18:27:04 | 16:27:04 | Oviedo | 33,2 s | abandonada | Entiende «quiero hacer una reserva», pregunta comensales y después pide repetición. |
| 292 | 19:31:47 | 17:31:47 | Oviedo | 12,2 s | abandonada | Solo saludo; `/voice` tardó 10,87 s en responder. |
| 293 | 19:32:46 | 17:32:46 | Oviedo | 25,0 s | abandonada | Entiende mañana a las diez y pregunta comensales; sin error Live registrado. |
| 294 | 19:45:08 | 17:45:08 | Oviedo | 51,9 s | abandonada | Sin caída técnica, pero propone una persona sin evidencia y no acepta la transcripción «No, para a cuatro». |
| 295 | 20:10:12 | 18:10:12 | Oviedo | 16,4 s | abandonada | «Perfecto» provoca un intento de confirmar una propuesta inexistente. El backend lo rechaza. |
| 296 | 20:17:50 | 18:17:50 | Oviedo | 12,1 s | error | Pide hablar con el restaurante. Transferencia deshabilitada por BD. Dos errores `Resource exhausted`; cierre técnico. |
| 297 | 20:20:33 | 18:20:33 | Oviedo | 11,4 s | abandonada | Falla Gemini durante el inicio. Primera frase: petición de repetir «lo último», sin saludo. Error inicial visible en Cloud Logging. |
| 298 | 20:20:43 | 18:20:43 | Oviedo | 18,6 s | error | Saludo, recuperación, transcripción «O.E» y segundo error de capacidad. |
| 299 | 20:29:20 | 18:29:20 | Salinas | 10,3 s | abandonada | Fallo durante el inicio; comienza pidiendo repetir «lo último». |
| 300 | 20:29:36 | 18:29:36 | Salinas | 1,4 s | error | Saludo cortado después de «Hola, buenas»; dos errores de capacidad. |
| 301 | 20:31:05 | 18:31:05 | Salinas | 2,1 s | error | Saludo cortado, disculpa parcial y segundo error de capacidad. |
| 302 | 20:32:29 | 18:32:29 | Alchi Burger | 50,3 s | error | Comprende fecha, hora, terraza, ocho y después cuatro personas. Dos fallos de capacidad; respuesta final cortada. |
| 303 | 21:14:13 | 19:14:13 | Oviedo | 14,7 s | abandonada | Solo saludo; sin caída Live registrada. |

Total del día: **3 completadas, 5 errores, 10 abandonadas y 0 transferidas**. «Abandonada» describe que no hubo gestión completada; por sí sola no demuestra que el cliente colgara voluntariamente ni que toda la conversación funcionara correctamente. Dos de esas llamadas abandonadas tuvieron un fallo de Gemini antes de recuperar audio.

## Transferencia: reconstrucción exacta

### Guardados en la aplicación

Cloud Logging registra dos `PUT /api/v1/ajustes/asistente` de Oviedo con respuesta 200:

- 20:15:49 Asturias / 18:15:49 UTC.
- 20:16:20 Asturias / 18:16:20 UTC.

El `updated_at` de `restaurantes` para Oviedo es **20:16:20.313932**, coincidiendo con el segundo guardado. La fila conserva:

```text
assistant_voice = Leda
assistant_dynamic_greeting = true
assistant_transfer_phone = ''
assistant_transfer_enabled = false
```

La aplicación guarda los cuatro campos del asistente juntos. «Deshacer» visualmente y volver a guardar **no devuelve las columnas a NULL**: guarda explícitamente los valores desactivados. `_apply_assistant_settings` los aplica por encima de Cloud Run. Esto es comportamiento comprobado del código y encaja con las marcas de tiempo de producción.

No existe en esta ruta un historial de antes/después de cada guardado. Podemos demostrar el resultado del segundo guardado; el cuerpo del primer PUT no está conservado en los logs consultados.

### Revisiones de Oviedo

| Revisión | Creación Asturias | Activación en entorno | Destino en entorno | Caller ID en entorno | Configuración efectiva de transferencia |
| --- | --- | --- | --- | --- | --- |
| 00130-cdd | 19:33:22 | false | vacío | vacío | Desactivada. Atiende la llamada 295. |
| 00131-4bq | 20:17:11 | true | `+34` incompleto | número terminado en 583 | Desactivada por los valores guardados en BD. Atiende la llamada 296. |
| 00132-z7t | 20:19:47 | true | número terminado en 583 | vacío | Sigue desactivada por BD. Atiende 297, 298 y 303. |
| 00133-zk9 | 21:15:49 | false | vacío | vacío | Desactivada; recibe actualmente el 100 % del tráfico de Oviedo. |

Sí ocurrió la equivocación de campo descrita: primero el número estaba en `TRANSFER_CALLER_ID` y el destino era solo `+34`; después se corrigió el destino y se vació Caller ID. **Pero no se llegó a ejecutar un Dial**, por lo que no hay evidencia de que un rechazo de Caller ID causara esos cortes.

En las conversaciones revisadas no se ejecutaron `solicitar_confirmacion_transferencia` ni `transferir_a_camarero`, y no hay eventos de `/voice/transfer-status`. En el estado actual tampoco hay una transferencia habilitada para demostrar.

### Qué significa Caller ID vacío

El código usa `TRANSFER_CALLER_ID` o, como respaldo, `TWILIO_SMS_FROM_NUMBER`. Si ambos están vacíos, omite `callerId` en `<Dial>` y Twilio usa normalmente el número del llamante en una llamada entrante. Un Caller ID explícito debe pertenecer a los casos admitidos por Twilio; no es el campo de destino. [Contrato de Twilio](https://www.twilio.com/docs/voice/twiml/dial).

Para activar esta funcionalidad ahora, el camino coherente es guardar **número de destino válido y transferencia activa en Ajustes → Asistente de Oviedo**. Cambiar únicamente las variables del administrador seguirá sin vencer el override de BD. Esta operación no se ha realizado durante la investigación.

## Cortes: error del proveedor y respuesta de la aplicación

Los siete intentos afectados comparten proveedor `vertex`, modelo `gemini-live-2.5-flash-native-audio` y región `europe-southwest1`. Las primeras interrupciones aparecen a las 20:18:01, 20:20:33, 20:20:52, 20:29:20, 20:29:37, 20:31:06 y 20:32:54 locales.

El mensaje recibido es:

```text
1011 None. Resource exhausted. Please try again later.
```

El código permite **un único reintento, después de 0,25 segundos**. Al repetirse el fallo, marca error y termina el controlador. El cierre del stream conduce a `/voice/post-stream`, que devuelve `<Hangup/>` salvo que la llamada ya tenga una transferencia autorizada y persistida.

Esto explica los cortes de las llamadas 296, 298, 300, 301 y 302. No fueron cierres normales por haber completado una reserva ni por `COLGAR_LLAMADA`; no habían completado ninguna gestión.

En Alchi Burger se contrastó además con Twilio: la llamada 302 duró 51 segundos, tuvo cero llamadas hijas y recibió un `<Hangup/>` del backend después del stream. El estado `completed` de Twilio significa que la llamada telefónica fue atendida y terminó; **no significa que la gestión del asistente terminara correctamente**. El backend conserva `error`.

### Cuota propia frente a capacidad compartida

La cuota actualmente publicada para ese modelo y región es **5.000** en `bidi_gen_concurrent_reqs_per_project_per_base_model`. Las instantáneas del backend muestran normalmente una llamada activa y un pico de dos en los intentos 297/298. No hay indicios de miles de sesiones producidas por estas demostraciones.

Cloud Monitoring no devolvió series para las consultas de cuota excedida y uso realizadas. **Ausencia de series no demuestra ausencia de agotamiento de cuota**. No se obtuvo un desglose interno del rechazo de Google ni una serie histórica que permita establecer su causa exacta.

La capacidad compartida del proveedor es una explicación plausible; no está demostrada frente a otras causas internas del servicio. Google documenta que `RESOURCE_EXHAUSTED` puede corresponder tanto a cuota como a sobrecarga compartida. [Errores de API](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-reference/api-errors), [capacidad compartida](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/resources/throughput-quota).

## Saludos extraños, reserva anterior y comprensión

### Petición de repetir antes de haber hablado

La rama de reconexión siempre solicita: «Perdona, se ha cortado un momento. ¿Puedes repetirme lo último, por favor?». No distingue si el saludo se emitió o si hubo una intervención del cliente. Las llamadas 297 y 299 fallan durante la apertura y esa frase se convierte en su primera intervención.

Es un fallo concreto del comportamiento de recuperación. Pedir que se repita una respuesta inexistente puede sonar como si se hubiera conservado una conversación anterior.

### Intento de confirmación después de «Perfecto»

En la llamada 295 hay un saludo normal, la transcripción del cliente «Perfecto» y un intento del modelo de ejecutar `confirmar_reserva`. El resultado es `propuesta_no_encontrada`; el asistente responde que no existe ninguna propuesta para confirmar.

No hay una reserva nueva creada ni una propuesta de una llamada anterior recuperada en ese intento. El controlador crea un contexto de reservas, un orquestador y una sesión nuevos por llamada. La reanudación de Gemini se limita al controlador de esa misma llamada y el prewarm se indexa por CallSid. La evidencia indica **una interpretación incorrecta del modelo**, no una fuga confirmada de memoria entre llamadas.

### La llamada de referencia ya tenía fricción

La 294, correspondiente a 17:45 UTC, no presenta `Resource exhausted`, pero tampoco fue perfecta: el asistente plantea «¿Sería para una persona?» sin que el cliente hubiera indicado ese número. Después, la transcripción «No, para a cuatro» no supera la extracción conservadora de comensales; «cuatro personas» sí lo hace.

Se reprodujo esta diferencia localmente, sin servicios externos: la pregunta no se reconoce como petición de comensales, la primera respuesta devuelve `None`, y la segunda devuelve `4`. Es una combinación de respuesta del modelo poco adecuada y un extractor que no cubre esa corrección con ruido de transcripción.

### Música y turnos de audio

El backend usa un umbral fijo de energía RMS para detectar audio activo. Tres frames consecutivos, unos 60 ms, pueden iniciar una intervención; un segundo de silencio la cierra. Música o conversaciones de fondo pueden activar esa detección y dificultar el cierre o la transcripción. Los temporizadores piden repetición después de 7 segundos sin respuesta o 12 segundos sin texto comprensible.

Además, mientras se reproduce la voz del asistente, **se descarta la entrada del cliente** hasta recibir el `mark` de Twilio que confirma su reproducción. Esto está registrado como `audio_cliente_descartado`; la mayoría de esos frames contienen silencio o fondo y el contador no permite saber cuánto habla útil se perdió. Si el usuario habla por encima del asistente, la aplicación puede perderlo.

Hay transcripciones incompletas y peticiones de repetición compatibles con condiciones acústicas difíciles. No se conservan grabaciones de audio que permitan medir o escuchar la música. Por ello no puede asignarse una proporción del fallo al ruido ni afirmarse que fue la causa de una transcripción concreta.

## Medidas propuestas y orden

### Prioridad inmediata: configuración y continuidad

1. **Configurar la transferencia desde su fuente efectiva.** Guardar en Ajustes → Asistente el destino y su activación. Comprobar lectura posterior y esperar la propagación a otras instancias, de hasta 30 segundos. Evitar apuntar al número del propio asistente o al mismo teléfono desde el que se está haciendo la demostración, que estaría ocupado.
2. **Mostrar en el administrador la configuración efectiva y su origen.** La pantalla debe indicar que un override de PostgreSQL está desactivando la transferencia aunque Cloud Run diga `true`. Si se desea volver a heredar el entorno, debe existir una operación explícita, auditada y soportada para ello.
3. **Validar la transferencia también en el administrador.** Rechazar activación con destino ausente o incompleto como `+34`; explicar la diferencia entre destino y Caller ID y validar el Caller ID cuando se especifique. La validación actual del editor cubre mensajería, no estos contratos.
4. **Añadir una salida de emergencia independiente de Gemini.** Tras fallos repetidos, reproducir un audio breve que explique el problema y permita una opción con consentimiento explícito para contactar con el local, por ejemplo mediante DTMF. El sistema no debe transferir automáticamente por ruido ni atribuir un error del proveedor al cliente.
5. **Reintentos acotados con espera progresiva y clasificación del error.** Los 0,25 s actuales pueden ser insuficientes ante un episodio de saturación. Debe mantenerse un límite de tiempo y una alternativa audible; aumentar reintentos indefinidamente tampoco garantiza servicio.
6. **Corregir la recuperación anterior al saludo.** Si no hubo interacción, recuperar la bienvenida. Si hubo respuesta, solicitar solo lo que se perdió. No emitir peticiones de repetición referidas a una intervención inexistente.

### Prioridad siguiente: conversación y diagnóstico

7. Evitar que una aceptación aislada tras el saludo provoque una acción de confirmación. Mantener el bloqueo de propuesta inexistente y dar al modelo una corrección natural para preguntar qué necesita el cliente, sin exponer estados técnicos de reserva.
8. Corregir la pregunta de comensales y soportar correcciones naturales con errores leves de transcripción; conservar el rechazo de números inventados o contradictorios.
9. Evaluar un detector de voz que distinga mejor habla y música, y una política de interrupciones de usuario. Verificar con audios locales representativos antes de consumir sesiones reales. El problema no se resuelve solo subiendo el temporizador.
10. Guardar una instantánea por llamada de ajustes efectivos, origen, modelo, región y revisión. Auditar antes/después de los ajustes de la aplicación sin almacenar secretos; conservar también causa técnica, reintentos y resultado real del Dial.
11. Registrar los errores Live con severidad y campos estructurados que permitan alertas. En las entradas consultadas, los fallos de capacidad aparecen como texto sin severidad ERROR; filtrar únicamente por severidad habría ocultado el incidente.
12. Verificar cuenta, región y credenciales de Voice de cada Caprichos para que el reconciliador pueda consultar los registros correctos. No asumir que US1 contiene llamadas procesadas en otra región.

Cambiar de región o proveedor puede estudiarse como contingencia, con verificación de modelo, disponibilidad, latencia y costes. **No se ha probado ni se garantiza que ese cambio elimine este episodio.** Para atribuir el rechazo interno a Google, hace falta su diagnóstico del modelo y región durante 18:18–18:33 UTC.

## Prueba de aceptación antes de la siguiente demostración

- Leer la configuración efectiva de la sede que va a recibir la llamada.
- Hacer una llamada nueva, oír una bienvenida completa y pedir hablar con el personal.
- Comprobar petición de consentimiento, aceptación, Dial saliente, respuesta del segundo teléfono y audio en ambos sentidos.
- Repetir con destino ocupado y sin respuesta para validar una salida comprensible.
- Verificar errores simulados de Gemini al conectar y durante una respuesta; ninguna prueba de este tipo debe terminar en un cuelgue silencioso ni iniciar con una falsa petición de repetir.
- Probar una nueva llamada después de una reserva y una respuesta aislada como «Perfecto»; no debe asumir una propuesta anterior.
- Ensayar conversación con ruido y habla superpuesta usando material local; confirmar que no se inventan personas, horas o zonas.

Estas pruebas reales de telefonía y proveedor todavía no se han ejecutado: la investigación no tenía autorización para activar servicios de pago o modificar producción.

## Verificación realizada y pendientes

Se ejecutaron satisfactoriamente **162 pruebas locales** existentes, con acceso a base de datos configurado contra un puerto local inexistente y sin `TEST_DATABASE_URL`:

```text
python -m pytest -q tests/test_telefonia_live.py tests/test_live_transfer_tool.py tests/test_live_orchestrator.py tests/test_restaurant_settings.py
115 passed

python -m pytest -q tests/test_telefonia_transfer.py tests/test_telefonia_server_voice.py tests/test_live_session.py
47 passed
```

Estos resultados verifican los contratos existentes con dependencias simuladas. No certifican disponibilidad de Gemini ni funcionamiento de una transferencia en producción. No se ejecutó la suite completa, integración PostgreSQL, pruebas reales de voz, despliegues ni builds de los clientes porque no se cambió código de esos componentes.

Pendientes: implementación de las correcciones, autorización para cambiar configuración de producción si se quiere activar la transferencia, recuperación del historial regional de Twilio de Caprichos, diagnóstico interno de Google y prueba telefónica completa.

## Referencias de código

- `Restaurantes/RestaurantesBackend/alchify/restaurant/settings.py`: guarda juntos los cuatro ajustes; valida destino en la aplicación.
- `Restaurantes/RestaurantesBackend/alchify/restaurant/runtime.py::_apply_assistant_settings`: precedencia de las columnas no NULL de PostgreSQL sobre Cloud Run.
- `Restaurantes/RestaurantesBackend/alchify/telephony/live.py`: controlador nuevo, prewarm, escucha, reintentos, petición de repetición y cierre tras error.
- `Restaurantes/RestaurantesBackend/alchify/telephony/live_prewarmer.py`: sesiones pendientes indexadas por CallSid.
- `Restaurantes/RestaurantesBackend/alchify/voice/live/orchestrator.py`: rechazo de propuesta inexistente y extracción conservadora de comensales.
- `Restaurantes/RestaurantesBackend/alchify/telephony/server.py::voice_post_stream`: decisión de Dial o Hangup tras el stream.
- `Restaurantes/RestaurantesBackend/alchify/telephony/transfer.py`: construcción del TwiML y fallback del Caller ID.
- `AlchifyAdministrador/src/server/actions.ts`: auditoría de guardados del entorno con nombres de variables y revisión, sin valores secretos.
- `AlchifyAdministrador/src/lib/cloud-env-validation.ts`: validación actual centrada en mensajería.
- `AlchifyAplicacion/Web/src/app/ajustes-informacion.tsx`: formulario y guardado conjunto de ajustes del asistente.

Los metadatos de auditoría permiten reconstruir quién guardó y qué revisión resultó, pero no contienen el historial de valores del entorno. Los valores de transferencia se reconstruyeron desde las revisiones conservadas en Cloud Run.
