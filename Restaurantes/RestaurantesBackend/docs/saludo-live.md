# Saludo de llamadas

`SALUDO_GRABACION=false` utiliza el WAV registrado por voz/franja horaria antes de
continuar Gemini Live. `true` activa saludo dinámico: prepara una sesión durante
el ringing por `CallSid` y la reutiliza en `/media`; si aún no está preparada,
el controlador conserva el arranque normal de la sesión. El modo dinámico no
requiere un recurso `greeting_audio` ni garantiza respaldo WAV si no está cargado.

El modelo recibe el prompt y contexto del restaurante. Para presentar reservas y
pedidos al saludar, indicarlo en el prompt registrado, condicionado a las
herramientas/modalidades activas. El campo histórico de saludo en BD no reemplaza
esa instrucción del flujo Live. No copiar una prohibición de pedidos de un prompt
antiguo a un restaurante que los ofrece.

Los cambios en prompt, instrucciones o modo de saludo se publican con una revisión
nueva desde el administrador. Para confirmar lo realmente dicho, probar una
llamada nueva y revisar el historial; una instrucción no acredita por sí sola la
verbalización. Ver [alta](../../../docs/alta-nuevo-cliente.md) y
[Pedidos](../../../docs/pedidos.md).
