# Clínica Dental Alchify

Clínica ficticia del proyecto Alchify. Su identidad, dirección y políticas se han
definido para desarrollar y comprobar el backend. No corresponde a un centro real.
El asistente atiende como Alchi de Clínica Dental Alchify, sin anunciar las citas
como simulaciones ni mencionar detalles del entorno técnico.

## Organización del contexto

La estructura separa información del negocio, horarios, catálogo de servicios,
instrucciones específicas y prompt general:

- [La clínica](assets/context/clinica_alchify.md): identidad, ubicación y atención.
- [Horario](assets/context/horario.md): apertura y reglas de agenda.
- [Tratamientos](assets/context/tratamientos.md): servicios y presupuestos.
- [Información práctica](assets/context/preguntas_frecuentes.md): citas y recepción.
- [Instrucciones específicas](assets/instructions/clinic.md).
- [Prompt del asistente](assets/prompts/system.md).

`clinic.json` registra los seis recursos con SHA-256 y configura la agenda de
30 minutos, lunes a viernes de 10 a 14 y de 16 a 21, zona Europe/Madrid.
El correo técnico usa el dominio reservado `.example`; no debe usarse como destino
de notificaciones reales. No se incluye un teléfono externo de recepción.

Para cargar los cambios, ejecuta `scripts/start_clinica_alchify.ps1` desde la raíz
del backend. Editar el Markdown de horario no cambia PostgreSQL: modifica también
el horario de `clinic.json` y aplica el perfil. Los cierres por fecha se configuran
con la API de horarios.
