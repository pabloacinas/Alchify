# Guion de Pruebas Manuales E2E (Llamada Real)

Este guion está preparado para que lo leas literalmente durante las llamadas telefónicas de prueba hacia Alchi. Asegúrate de tener el servidor local (`uvicorn alchify.telephony.server:app --port 5050`) y `ngrok` corriendo, y guarda los logs del terminal tras las llamadas.

---

### E2E-01 | Reserva Fluida + Confirmación en WhatsApp
**Objetivo:** Flujo ideal de reserva y transición de voz a WhatsApp.
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Hola, me gustaría reservar una mesa para 4 personas esta noche a las 21:00. Me llamo Carlos."
*   **Asistente:** *(Debe extraer todos los datos de golpe y pedir confirmación del número desde el que llamas)*.
*   **Usuario:** "Sí, es correcto."
*   **Acción final:** Cuelgas. Revisa tu móvil, deberías recibir un WhatsApp de Twilio. Responde "CONFIRMAR" a ese mensaje.

---

### E2E-02 | RAG en Llamada (Context Switching)
**Objetivo:** Interrumpir el flujo de reserva con una pregunta del menú y luego retomarlo.
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Hola, quería hacer una reserva, pero antes me gustaría saber ¿qué tenéis de postre?"
*   **Asistente:** *(Lee la lista de postres buscando en el documento de contexto RAG)*.
*   **Usuario:** "Ah, qué buena pinta. Vale, pues quiero reservar mesa para 2 el próximo viernes a las 14:00. Soy Carlos."
*   **Asistente:** *(Debe recordar que querías reservar y procesar los nuevos datos)*.
*   **Usuario:** "Sí, todo correcto."

---

### E2E-03 | Tolerancia al Ruido / Titubeos
**Objetivo:** Validar que el STT y el LLM extraen datos aunque hables mal o haya ruido.
*   **Acción previa:** Pon música de fondo moderada o haz la llamada desde la calle si puedes.
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Eh... hola... sí, mira, estaba buscando... bueno, quería una mesa para... uf, no sé, para 3 personas. Sí, para 3. Eh... mañana a las... a las dos y media de la tarde. A nombre de Carlos."
*   **Asistente:** *(Debe filtrar los titubeos y entender: 3 personas, mañana, 14:30)*.
*   **Usuario:** "Sí, exacto."

---

### E2E-04 | Sobreaforo (Negociación)
**Objetivo:** Forzar al asistente a buscar huecos alternativos.
*   **Acción previa:** Asegúrate de saber qué hora de qué día está llena en tu base de datos (por ejemplo, imagina que el Sábado a las 21:00 está completamente lleno).
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Hola, quiero mesa para 2 este sábado a las 21:00."
*   **Asistente:** *(Debe avisarte de que no hay aforo y ofrecerte +/- 30 minutos, ej: 20:30 o 21:30)*.
*   **Usuario:** "Vaya... bueno, pues pónmela a las 20:30 entonces. A nombre de Carlos."
*   **Asistente:** *(Confirma el cambio)*.
*   **Usuario:** "Sí, gracias."

---

### E2E-05 | Cancelación por Voz
**Objetivo:** Cancelar una reserva existente dando un código alfanumérico.
*   **Acción previa:** Ten a mano el código de confirmación corto (ej: `AB12`) de la reserva `E2E-01` o cualquier otra que esté en la base de datos.
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Hola, tengo un imprevisto y necesito cancelar una reserva que tenía."
*   **Asistente:** *(Te pide el código de confirmación)*.
*   **Usuario:** "Sí, el código es [Di el código lentamente, letra a letra. Ej: A de Alicante, B de Barcelona, 1, 2]."
*   **Asistente:** *(Encuentra la reserva en la BD, lee los datos y te pregunta si estás seguro de cancelar)*.
*   **Usuario:** "Sí, cancelar."

---

### E2E-06 | Abandono (Hangup)
**Objetivo:** Validar que el servidor limpia la memoria y el hilo si el usuario cuelga de golpe.
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Hola, quiero mesa para el jueves."
*   **Asistente:** "¿A qué hora y para cuántas personas?"
*   **Acción final:** Cuelga la llamada repentinamente sin responder.
*   **Verificación:** Observa en los logs (`llamadas_logs.txt`) que el WebSocket de Twilio detecta la desconexión (`Stream detenido`) y no se queda consumiendo API.

---

### E2E-07 | Corrección de datos en tiempo real
**Objetivo:** Validar que el asistente puede rectificar un dato durante el proceso de captura antes de terminar.
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Hola, quería reservar mesa para 5 personas mañana a las 21:00."
*   **Asistente:** *(Extrae los datos y te pide el teléfono o confirmación)*.
*   **Usuario:** "Espera, perdona, al final seremos 6 personas, no 5. Mi nombre es Carlos."
*   **Asistente:** *(Debe actualizar el número de personas a 6 y continuar el flujo con el nuevo dato)*.
*   **Usuario:** "Sí, correcto, a las 21:00 para 6 personas."

---

### E2E-08 | Modificación de Reserva Existente
**Objetivo:** Modificar una reserva ya registrada aportando el código alfanumérico.
*   **Acción previa:** Ten a mano el código de confirmación corto (ej: `AB12`) de una reserva pendiente o confirmada.
*   **Asistente:** *(Descuelga)* "Hola, soy Alchi..."
*   **Usuario:** "Hola, quería modificar una reserva que tengo."
*   **Asistente:** *(Te pide el código de confirmación)*.
*   **Usuario:** "Sí, el código es [Di el código lentamente]. Quería cambiar la hora, en vez de a las 21:00 llegaremos a las 21:30."
*   **Asistente:** *(Encuentra la reserva en la BD, comprueba si hay hueco a las 21:30 y te pide confirmar la modificación)*.
*   **Usuario:** "Sí, cámbialo a las 21:30."
