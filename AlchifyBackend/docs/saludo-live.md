# Saludo de llamadas

`SALUDO_GRABACION=false` (valor predeterminado) conserva el saludo WAV por voz y franja horaria antes de conectar Gemini Live.

`SALUDO_GRABACION=true` prepara una única sesión Gemini Live durante el ringing, indexada por `CallSid`; el saludo configurado del restaurante se genera en streaming y esa misma sesión continúa la conversación. Si el prewarm falla antes de abrir `/media`, el stream usa el saludo WAV tradicional como fallback.
