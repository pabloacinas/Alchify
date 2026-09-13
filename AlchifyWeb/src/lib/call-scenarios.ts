export type CallStep = {
  speaker: "Cliente" | "Alchi";
  text: string;
  action: string;
  stage: number;
  audioNumber: number;
};

export type CallScenario = {
  id: string;
  audioDirectory: string;
  name: string;
  title: string;
  result: string;
  summary: string;
  steps: CallStep[];
};

const greeting = "¡Hola! Gracias por llamar a Alchi Burger. ¿En qué puedo ayudarte?";

export const callScenarios: CallScenario[] = [
  {
    id: "crear", audioDirectory: "crear-reserva", name: "Reservar",
    title: "Una llamada. Todo en su sitio.", result: "Reserva confirmada",
    summary: "Pedro · 4 personas · Viernes · 22:30 · Terraza",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola, buenas. Quería reservar para cenar este viernes.", action: "Recoge el día solicitado.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "Claro. ¿Para cuántas personas?", action: "Pregunta el número de comensales.", stage: 1, audioNumber: 2 },
      { speaker: "Cliente", text: "Para cuatro.", action: "Indica el tamaño de la reserva.", stage: 1, audioNumber: 2 },
      { speaker: "Alchi", text: "¿A qué hora os gustaría venir?", action: "Solicita la hora.", stage: 1, audioNumber: 3 },
      { speaker: "Cliente", text: "Sobre las diez y media de la noche.", action: "Indica la hora preferida.", stage: 1, audioNumber: 3 },
      { speaker: "Alchi", text: "Perfecto. ¿Preferís comedor o terraza?", action: "Pregunta la zona preferida.", stage: 1, audioNumber: 4 },
      { speaker: "Cliente", text: "Terraza, si puede ser.", action: "Elige terraza.", stage: 1, audioNumber: 4 },
      { speaker: "Alchi", text: "Sí, tengo disponibilidad en terraza a las diez y media. ¿A nombre de quién hago la reserva?", action: "Comprueba disponibilidad y pide el nombre.", stage: 1, audioNumber: 5 },
      { speaker: "Cliente", text: "A nombre de Pedro.", action: "Completa el nombre.", stage: 1, audioNumber: 5 },
      { speaker: "Alchi", text: "¿Me indicas un teléfono de contacto?", action: "Solicita el contacto.", stage: 1, audioNumber: 6 },
      { speaker: "Cliente", text: "Usa este mismo.", action: "Confirma el teléfono de la llamada.", stage: 1, audioNumber: 6 },
      { speaker: "Alchi", text: "Perfecto. Serían cuatro personas este viernes a las diez y media de la noche, en terraza, a nombre de Pedro. ¿Lo confirmo?", action: "Resume los datos y solicita confirmación.", stage: 2, audioNumber: 7 },
      { speaker: "Cliente", text: "Sí, perfecto.", action: "Autoriza el registro.", stage: 2, audioNumber: 7 },
      { speaker: "Alchi", text: "Listo, la reserva está confirmada. Te hemos enviado un comprobante por whatsapp. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!", action: "Registra la reserva y envía el comprobante.", stage: 3, audioNumber: 8 },
    ],
  },
  {
    id: "modificar", audioDirectory: "modificar-reserva", name: "Modificar",
    title: "Cambian los planes. Cambia la reserva.", result: "Reserva actualizada",
    summary: "Javier · 8 personas · Viernes · 21:00",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola. Tengo una reserva para este viernes a nombre de Javier y quería cambiarla.", action: "Localiza la reserva.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "He encontrado una reserva para cinco personas a las nueve de la noche. ¿Qué quieres modificar?", action: "Verifica los datos actuales.", stage: 1, audioNumber: 2 },
      { speaker: "Cliente", text: "Al final vamos a ser ocho.", action: "Solicita el cambio de comensales.", stage: 2, audioNumber: 2 },
      { speaker: "Alchi", text: "Déjame comprobar... Hay disponibilidad para ocho personas a las nueve. ¿Quieres que cambie la reserva de cinco a ocho personas?", action: "Comprueba disponibilidad y pide confirmación.", stage: 2, audioNumber: 3 },
      { speaker: "Cliente", text: "Sí, por favor.", action: "Autoriza la modificación.", stage: 2, audioNumber: 3 },
      { speaker: "Alchi", text: "Hecho. La reserva queda modificada para ocho personas a las nueve de la noche.", action: "Aplica el cambio.", stage: 3, audioNumber: 4 },
      { speaker: "Cliente", text: "Perfecto, muchas gracias.", action: "Recibe la confirmación del cliente.", stage: 3, audioNumber: 4 },
      { speaker: "Alchi", text: "A ti. ¡Hasta el viernes!", action: "Cierra la llamada.", stage: 3, audioNumber: 5 },
    ],
  },
  {
    id: "cancelar", audioDirectory: "cancelar-reserva", name: "Cancelar",
    title: "Una cancelación, bien resuelta.", result: "Reserva cancelada",
    summary: "Pedro · 4 personas · Viernes · 22:30 · Terraza",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola, quería cancelar una reserva que tengo para este viernes a nombre de Pedro.", action: "Localiza la reserva.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "He encontrado una reserva para cuatro personas a las diez y media de la noche, en terraza. ¿Es esa?", action: "Identifica la reserva.", stage: 1, audioNumber: 2 },
      { speaker: "Cliente", text: "Sí, esa misma.", action: "Confirma la reserva localizada.", stage: 1, audioNumber: 2 },
      { speaker: "Alchi", text: "¿Confirmas que quieres cancelarla?", action: "Solicita autorización.", stage: 2, audioNumber: 3 },
      { speaker: "Cliente", text: "Sí.", action: "Autoriza la cancelación.", stage: 2, audioNumber: 3 },
      { speaker: "Alchi", text: "Listo, la reserva ha quedado cancelada.", action: "Cancela la reserva.", stage: 3, audioNumber: 4 },
      { speaker: "Cliente", text: "Perfecto, gracias.", action: "Recibe la confirmación.", stage: 3, audioNumber: 4 },
      { speaker: "Alchi", text: "Gracias a ti por avisarnos. ¡Hasta otra!", action: "Cierra la llamada cordialmente.", stage: 3, audioNumber: 5 },
    ],
  },
  {
    id: "consultas", audioDirectory: "consultas-carta", name: "Consultar",
    title: "Las dudas también se resuelven por teléfono.", result: "Consulta resuelta",
    summary: "Terraza · Aire acondicionado · Cocina hasta las 15:30 · Aparcamiento privado",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola. Una pregunta, ¿tenéis terraza?", action: "Identifica la primera consulta.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "Sí. Tenemos una terraza con barra propia y columpios para que jueguen los niños.", action: "Responde sobre la terraza.", stage: 1, audioNumber: 2 },
      { speaker: "Cliente", text: "Vale. ¿Y el comedor tiene aire acondicionado?", action: "Pregunta por las instalaciones.", stage: 1, audioNumber: 2 },
      { speaker: "Alchi", text: "Sí, el comedor interior dispone de aire acondicionado.", action: "Responde sobre el comedor.", stage: 1, audioNumber: 3 },
      { speaker: "Cliente", text: "Perfecto. Y otra cosa, ¿hasta qué hora abre la cocina?", action: "Pregunta por el horario de cocina.", stage: 1, audioNumber: 3 },
      { speaker: "Alchi", text: "La cocina está abierta hasta las 3 y media de la tarde.", action: "Responde sobre el horario.", stage: 2, audioNumber: 4 },
      { speaker: "Cliente", text: "Vale, gracias. ¿Y se puede aparcar por allí?", action: "Pregunta por el aparcamiento.", stage: 2, audioNumber: 4 },
      { speaker: "Alchi", text: "Sí, tenemos aparcamento privado exclusivo para clientes.", action: "Responde sobre el aparcamiento.", stage: 2, audioNumber: 5 },
      { speaker: "Cliente", text: "Perfecto, era eso. Muchas gracias.", action: "Da la consulta por resuelta.", stage: 3, audioNumber: 5 },
      { speaker: "Alchi", text: "A ti. ¡Hasta pronto!", action: "Cierra la llamada.", stage: 3, audioNumber: 6 },
    ],
  },
];
