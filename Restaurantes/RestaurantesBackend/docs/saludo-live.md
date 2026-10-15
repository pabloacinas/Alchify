# Saludo de llamadas

`SALUDO_GRABACION=false` (valor predeterminado) conserva el saludo WAV por voz y franja horaria antes de conectar Gemini Live.

`SALUDO_GRABACION=true` prepara una única sesión Gemini Live durante el ringing, indexada por `CallSid`; el modelo improvisa un saludo breve y natural en streaming, adecuado al restaurante y al momento del día, y esa misma sesión continúa la conversación. No se le entrega ninguna frase de saludo prefijada. Si el prewarm falla antes de abrir `/media`, el stream usa el saludo WAV tradicional como fallback.
