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

const greeting =
  "¡Hola! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?";

export const callScenarios: CallScenario[] = [
  {
    id: "crear", audioDirectory: "crear-reserva", name: "Reservar",
    title: "Una llamada. Todo en su sitio.", result: "Reserva confirmada",
    summary: "Pedro · 4 personas · Miércoles 5 de agosto · 22:30",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada y abre la conversación.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola, buenas. Mira quería reservar para cenar el miércoles.", action: "Recoge el día solicitado.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "¿Para qué hora y cuántas personas sería?", action: "Solicita los datos necesarios para consultar disponibilidad.", stage: 1, audioNumber: 2 },
      { speaker: "Cliente", text: "¿Podría ser para las 10:30 de la noche para cuatro personas?", action: "Recoge hora y número de comensales.", stage: 1, audioNumber: 2 },
      { speaker: "Alchi", text: "Perfecto, sí hay disponibilidad en el salón principal. ¿A nombre de quién ponemos la reserva y qué teléfono de contacto tiene?", action: "Comprueba disponibilidad y pide los datos de contacto.", stage: 1, audioNumber: 3 },
      { speaker: "Cliente", text: "A nombre de Pedro y el teléfono es el 684 633 443.", action: "Completa los datos de la reserva.", stage: 1, audioNumber: 3 },
      { speaker: "Alchi", text: "Para confirmar, sería una reserva para cuatro personas el miércoles 5 de agosto a las 22:30, a nombre de Pedro con el teléfono 684 633 443. ¿Es correcto?", action: "Resume los datos y solicita confirmación.", stage: 2, audioNumber: 4 },
      { speaker: "Cliente", text: "Sí, es correcto.", action: "Autoriza el registro de la reserva.", stage: 2, audioNumber: 4 },
      { speaker: "Alchi", text: "Estupendo, tu reserva queda confirmada y te acabamos de enviar un resguardo y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!", action: "Registra la reserva y envía el resguardo.", stage: 3, audioNumber: 5 },
    ],
  },
  {
    id: "modificar", audioDirectory: "modificar-reserva", name: "Modificar",
    title: "Cambian los planes. Cambia la reserva.", result: "Reserva actualizada",
    summary: "Javier · 8 personas · Viernes · 21:00",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada y abre la conversación.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola, buenas. Tenía una reserva a nombre de Javier este viernes.", action: "Recoge los datos para localizar la reserva.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "¡Hola, Javier! Sí, veo en el sistema una reserva para ustedes de 5 personas este viernes a las 21:00h. ¿Es correcto?", action: "Localiza la reserva y verifica sus datos.", stage: 1, audioNumber: 2 },
      { speaker: "Cliente", text: "Sí, es correcto. Mira, te dije que íbamos cinco, pero al final vamos a ir ocho. ¿Podría ser?", action: "Solicita el cambio de comensales.", stage: 2, audioNumber: 2 },
      { speaker: "Alchi", text: "De acuerdo, he verificado la disponibilidad y he modificado la reserva para 8 personas a las 21:00h. Recibirás un nuevo comprobante en tu móvil. ¿Sería todo?", action: "Comprueba disponibilidad, modifica y notifica.", stage: 3, audioNumber: 3 },
      { speaker: "Cliente", text: "Sí, eso es todo. ¡Muchísimas gracias!", action: "Cierra la llamada con la modificación confirmada.", stage: 3, audioNumber: 3 },
    ],
  },
  {
    id: "cancelar", audioDirectory: "cancelar-reserva", name: "Cancelar",
    title: "Una cancelación, bien resuelta.", result: "Reserva cancelada",
    summary: "Pedro · Miércoles · 22:30 · Mesa liberada",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada y abre la conversación.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola, buenas tardes, mira, tenía una reserva para el miércoles a nombre de Pedro. Era porque la quería cancelar.", action: "Recoge los datos para localizar la reserva.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "Perfecto, he encontrado una reserva para Pedro el miércoles a las 22:30h para 4 personas. ¿Confirmas que quieres proceder con la cancelación?", action: "Identifica la reserva y pide confirmación.", stage: 2, audioNumber: 2 },
      { speaker: "Cliente", text: "Sí, es esa, cancelada.", action: "Autoriza la cancelación.", stage: 2, audioNumber: 2 },
      { speaker: "Alchi", text: "Tu reserva ha sido cancelada correctamente y la mesa queda libre en el sistema. ¡Gracias por avisar con antelación y hasta pronto!", action: "Cancela la reserva y libera la mesa.", stage: 3, audioNumber: 3 },
    ],
  },
  {
    id: "consultas", audioDirectory: "consultas-carta", name: "Consultar",
    title: "Las dudas también se resuelven por teléfono.", result: "Consulta resuelta",
    summary: "Terraza · Cocina hasta las 23:30 · Opciones sin gluten y vegetales",
    steps: [
      { speaker: "Alchi", text: greeting, action: "Atiende la llamada y abre la conversación.", stage: 0, audioNumber: 1 },
      { speaker: "Cliente", text: "Hola, buenas. Quería saber si hoy tenéis abierta la terraza y hasta qué hora tenéis operativa la cocina por la noche.", action: "Identifica una consulta sobre el local.", stage: 0, audioNumber: 1 },
      { speaker: "Alchi", text: "¡Buenas! Sí, hoy disponemos de mesas habilitadas y climatizadas en terraza. La cocina permanece operativa de forma ininterrumpida hasta las 23:30h. ¿Deseabas reservar o tienes alguna duda más?", action: "Consulta la información configurada del restaurante.", stage: 1, audioNumber: 2 },
      { speaker: "Cliente", text: "¡Qué bien! Y una duda rápida sobre la carta: ¿disponéis de pan sin gluten para las hamburguesas y alguna opción vegetariana?", action: "Amplía la consulta con necesidades alimentarias.", stage: 1, audioNumber: 2 },
      { speaker: "Alchi", text: "¡Sí, por supuesto! Todas nuestras hamburguesas pueden servirse en pan artesano sin gluten libre de trazas y además disponemos de tres opciones plant-based exquisitas en nuestra carta. ¿Te interesaría reservar mesa o tienes alguna otra duda?", action: "Responde usando la carta y la información de alérgenos.", stage: 2, audioNumber: 3 },
      { speaker: "Cliente", text: "¡Ay, qué maravilla! Con eso es suficiente, era para organizarnos. Muchísimas gracias por todo, nos vemos esta noche.", action: "Da la consulta por resuelta.", stage: 2, audioNumber: 3 },
      { speaker: "Alchi", text: "¡Un placer atenderte, Elena! Muchísimas gracias por contactar con Alchi Burger y feliz tarde.", action: "Cierra la llamada cordialmente.", stage: 3, audioNumber: 4 },
    ],
  },
];
