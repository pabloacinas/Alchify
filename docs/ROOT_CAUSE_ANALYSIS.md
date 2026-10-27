# Revisión del asistente de WhatsApp

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

## Alcance investigado

Se revisaron `messaging/chatbot.py`, el webhook `/whatsapp/reply`, los validadores y la fachada de reservas, la entidad `WhatsAppChatSession`, la configuración de Gemini, y la implementación de Gemini Live (tools, orquestador y sesión). También se analizó completa la exportación `C:\Users\Usuario\Downloads\chatAlchi.zip` (29 de agosto–2 de septiembre de 2026) y se convirtieron sus secuencias relevantes en regresiones multiturno.

La exportación confirma, entre otros, estos fallos sistémicos: `create` secuestra tres peticiones explícitas consecutivas de modificar `767436`; una consulta de `208509` lista todas las reservas repetidamente y finalmente entra por error en `confirm_modify`; `4 am` se convierte en `16:00`; un error de horario expone tres veces instrucciones internas; una pausa de unas tres horas pierde la recogida de datos; y varias inferencias/timeouts terminan en el mensaje genérico del webhook.

## Máquina de estados anterior

`idle`, `collect_create`, `confirm_create`, `select_modify`, `collect_modify`, `confirm_modify`, `select_cancel` y `confirm_cancel`. No existe un estado de selección común ni uno de consulta: `consult` lista todas las reservas y borra el estado. La referencia se guarda sólo de forma accidental en los flujos de modificar/cancelar.

## Causas raíz

1. **El estado anterior anula el turno actual.** En `_process`, después de interpretar el mensaje, `collect_create` cambia cualquier intent salvo FAQ o reset a `create`; `collect_modify` hace lo propio con `modify`; y `select_*` impone la operación originalmente elegida. Por ello una petición explícita de modificar o cancelar se convierte en una continuación de crear.

2. **No hay una entidad conversacional de reserva seleccionada.** Consultar hace `state.clear()` y devuelve la lista completa; modificar y cancelar implementan selección separada. El resultado es pérdida de referencia, listados repetidos y transiciones incorrectas entre consultar/modificar/cancelar.

3. **Slots sin procedencia ni ambigüedad.** Gemini entrega valores planos y el backend los mezcla sin saber si fueron dichos explícitamente, inferidos o asociados a otro campo. Además `validar_fecha_hora_live` convierte una hora de 1–11 en PM si está abierta: carece de señal AM/PM, por lo que puede convertir erróneamente `4 am` en `16:00`.

4. **Dominio y presentación están mezclados.** Los validadores devuelven instrucciones para un LLM (por ejemplo «Consulta tu contexto…») y el chatbot las muestra tras quitar sólo `Error:`. Esto permite que texto interno llegue al cliente.

5. **Una caducidad borra demasiado.** `SESSION_TTL=30 min` borra `state` e historial juntos; además se reinicia en cada mensaje. La vida de la conversación, la referencia de reserva, datos recogidos y propuesta de mutación no tienen políticas independientes. Sólo las propuestas deberían expirar de forma corta.

6. **Presupuesto de tiempo incoherente.** Vertex tiene 8 s por petición y se reintenta ante JSON inválido; el webhook espera sólo 12 s. Dos intentos pueden superar sistemáticamente el límite externo y producir la respuesta genérica observada. Los fallos no se clasifican suficientemente.

7. **Bloqueo de sesión durante red.** `process_message` adquiere `SELECT … FOR UPDATE` y llama a Gemini dentro de la misma transacción. Un turno lento bloquea mensajes posteriores del mismo cliente y consume una conexión de base de datos durante inferencia.

8. **Live es más robusto por contrato, no por modelo.** Gemini Live usa herramientas con schemas, prepara propuestas separadas de confirmarlas, registra turnos, conserva propuestas con operación/payload/versión/TTL y deduplica ejecuciones. WhatsApp sólo pide JSON y mezcla planificación, transición, dominio y respuesta en una función.

## Arquitectura objetivo

WhatsApp pasa a tener: interpretación limitada por schema; intención explícita separada de una continuación; ambigüedades y evidencia de slots; una selección común (`selected_reservation`); preparación y confirmación deterministas; mensajes de dominio aptos para usuario y una barrera adicional de presentación; y persistencia con TTLs separados. FAQ suspende el flujo, una acción explícita lo reemplaza, y una referencia inequívoca permite continuarlo. Las mutaciones siguen requiriendo una propuesta ligada a operación, payload, versión y expiración.

La llamada al modelo se hace fuera del bloqueo de fila. Después se adquiere el bloqueo, se compara la revisión y sólo entonces se aplica el turno y cualquier mutación determinista. Si cambió la sesión, se descarta la interpretación obsoleta y se repite sobre el estado reciente. Por tanto no se mantiene una transacción durante red y tampoco se ejecuta una mutación antes del control de concurrencia.
