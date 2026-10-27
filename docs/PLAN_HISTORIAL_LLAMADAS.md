# Plan y alcance del historial de llamadas

> **Referencia histórica.** Conserva decisiones/evidencias de su fecha; los estados,
> revisiones, modelos y resultados de pruebas que aparecen no describen necesariamente
> la versión actual. Para operar usa el [índice vigente](README.md),
> [alta de restaurantes](alta-nuevo-cliente.md), [modelo de datos](modelo-de-datos.md)
> y [pruebas](pruebas.md). No ejecutar comandos antiguos de migración o despliegue
> como procedimiento habitual.

## Objetivo

Guardar en PostgreSQL el historial de las llamadas telefónicas, sin guardar
audio, mediante una copia textual del log operativo de cada llamada.

## Implementación

- `llamadas`: una fila por llamada con un id entero autoincremental, teléfono,
  fechas, estado, FK opcional `reserva_id` hacia `reservas.id`, código de
  reserva, log de conversación, log técnico completo y latencias agregadas en
  segundos (con dos decimales).
- Índices por teléfono/fecha y reserva.
- Migración Alembic `5f4e2c9a7b11_call_history.py`.
- Migración incremental `7b8d1e4c9a20_call_history_reservation_fk.py` para
  sustituir UUID por identidad BIGINT, añadir la FK de reserva y retirar
  identificadores de Twilio, restaurante y teléfono normalizado.
- Migración `8c2f6a1d4e30_reorder_calls_and_seconds.py` para colocar `id` como
  primera columna física y convertir las latencias históricas de milisegundos
  a segundos.
- Migración `9d4e7f2a1b30_latency_precision_seconds.py` para limitar las
  latencias a dos decimales (`NUMERIC(10,2)`).
- Migración `a6b5c4d3e2f1_call_raw_log.py` para retirar
  `llamadas_mensajes` y añadir `llamadas.log_crudo`.
- Migración `b7c6d5e4f3a2_call_real_log.py` para añadir `llamadas.log_real`,
  copia literal de la salida de terminal por llamada.
- `ConversationAuditService` para escribir sesiones, códigos, métricas y el
  log completo sin acoplar el flujo a SQLAlchemy.
- Integración en Gemini Live:
  - inicia la sesión al recibir `start` de Twilio;
  - guarda un registro de conversación y una copia textual completa del log
    técnico de la llamada;
  - guarda el código cuando una herramienta de reserva lo devuelve;
  - mide la latencia del saludo inicial;
  - mide cada turno desde la transcripción final del cliente hasta el primer
    audio del asistente y calcula media, mínimo y máximo;
  - si falla una escritura, la llamada continúa y se registra el error técnico.

## Retención y límites actuales

No se ejecuta todavía ningún borrado automático. La retención se decidirá en
una fase posterior. No se crean endpoints de consulta en esta fase y no se
guardan audios ni payloads completos de Twilio/Gemini.

## Comprobación operativa realizada

- Compilación estática correcta.
- Migración aplicada en PostgreSQL local.
- Contenedores PostgreSQL y backend saludables.
- Tabla `llamadas` comprobada dentro del contenedor.
- No se ejecutó la suite de tests en esta fase.

La conversión de UUID a identidad BIGINT no tiene downgrade automático: al
eliminarse los UUID y los identificadores de integración de la tabla, una
vuelta atrás requeriría una migración de datos diseñada explícitamente.
