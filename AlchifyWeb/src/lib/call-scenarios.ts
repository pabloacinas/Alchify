export type CallStep = {
  speaker: "Cliente" | "Alchi";
  text: string;
  action: string;
  stage: number;
  atSeconds?: number;
};
export type CallScenario = {
  id: string;
  name: string;
  title: string;
  result: string;
  summary: string;
  steps: CallStep[];
  audioSrc?: string;
};
/** Optional audioSrc: one complete recording per scenario. Set atSeconds on every step to match the recording. Leave audioSrc absent for visual playback. */
export const callScenarios: CallScenario[] = [
  {
    id: "crear",
    name: "Reservar",
    title: "Una llamada. Todo en su sitio.",
    result: "Reserva confirmada",
    summary: "Rosario · 6 personas · 21:30 · Terraza · M7 + M8",
    steps: [
      {
        speaker: "Cliente",
        text: "Hola, ¿tenéis sitio el sábado 12 de septiembre a las nueve y media para seis en la terraza?",
        action: "Recoge fecha, hora, comensales y zona.",
        stage: 0,
      },
      {
        speaker: "Alchi",
        text: "Sí, hay sitio a las 21:30 para seis en la terraza. ¿Quieres que haga la reserva?",
        action: "Consulta la disponibilidad antes de pedir el nombre.",
        stage: 1,
      },
      {
        speaker: "Cliente",
        text: "Sí, a nombre de Rosario Díaz.",
        action: "Recoge el nombre para la reserva.",
        stage: 1,
      },
      {
        speaker: "Alchi",
        text: "Sería el sábado 12, a las 21:30, para seis en la terraza, a nombre de Rosario. ¿Es correcto?",
        action: "Resume los datos y solicita confirmación.",
        stage: 2,
      },
      {
        speaker: "Cliente",
        text: "Sí, perfecto.",
        action: "Comprueba de nuevo la disponibilidad y registra la reserva.",
        stage: 2,
      },
      {
        speaker: "Alchi",
        text: "Tu reserva está confirmada. Recibirás el resguardo en tu teléfono. ¡Hasta el sábado!",
        action:
          "Asigna M7 + M8 y prepara el resguardo según el canal configurado.",
        stage: 3,
      },
    ],
  },
  {
    id: "modificar",
    name: "Modificar",
    title: "Cambian los planes. Cambia la reserva.",
    result: "Reserva actualizada",
    summary: "Ana · 4 personas · Nueva hora: 21:30 · Comedor",
    steps: [
      {
        speaker: "Cliente",
        text: "Tengo la reserva A1203 para el sábado a las nueve. ¿Podemos ir a las nueve y media?",
        action: "Localiza la reserva con los datos del cliente.",
        stage: 0,
      },
      {
        speaker: "Alchi",
        text: "Tu reserva es para cuatro personas en el comedor. Voy a comprobar las 21:30.",
        action: "Consulta disponibilidad excluyendo la reserva original.",
        stage: 1,
      },
      {
        speaker: "Alchi",
        text: "Hay sitio. Cambiaría la hora de las 21:00 a las 21:30 y mantendría los demás datos. ¿Confirmas el cambio?",
        action: "Presenta el cambio sin modificar todavía la reserva.",
        stage: 2,
      },
      {
        speaker: "Cliente",
        text: "Sí, confirmado.",
        action: "Valida y aplica el cambio autorizado.",
        stage: 2,
      },
      {
        speaker: "Alchi",
        text: "Listo, tu reserva queda para el sábado a las 21:30.",
        action: "Actualiza la reserva en la agenda.",
        stage: 3,
      },
    ],
  },
  {
    id: "cancelar",
    name: "Cancelar",
    title: "Una cancelación, bien resuelta.",
    result: "Reserva cancelada",
    summary: "Ana · A1203 · La mesa vuelve a estar disponible",
    steps: [
      {
        speaker: "Cliente",
        text: "Quiero cancelar mi reserva A1203 para el sábado.",
        action: "Busca la reserva del cliente.",
        stage: 0,
      },
      {
        speaker: "Alchi",
        text: "Es la reserva de Ana para cuatro personas a las 21:00 en el comedor. ¿Confirmas que quieres cancelarla?",
        action: "Identifica la reserva y pide confirmación.",
        stage: 2,
      },
      {
        speaker: "Cliente",
        text: "Sí, cancélala, por favor.",
        action: "Registra la cancelación autorizada.",
        stage: 2,
      },
      {
        speaker: "Alchi",
        text: "Tu reserva ha quedado cancelada. Gracias por avisar.",
        action: "Libera la mesa y prepara el aviso según la configuración.",
        stage: 3,
      },
    ],
  },
  {
    id: "basic",
    name: "Solicitud Basic",
    title: "Alchi atiende. Tu equipo decide.",
    result: "Solicitud pendiente",
    summary: "Pablo · 5 personas · 21:30 · Comedor · Sin mesa asignada",
    steps: [
      {
        speaker: "Cliente",
        text: "Quería reservar para cinco el sábado a las nueve y media en el comedor.",
        action: "Recoge los datos de la solicitud.",
        stage: 0,
      },
      {
        speaker: "Alchi",
        text: "Puedo enviar la solicitud al restaurante para que revise la disponibilidad. ¿A nombre de quién?",
        action: "En Basic, la disponibilidad la decide el restaurante.",
        stage: 1,
      },
      {
        speaker: "Cliente",
        text: "Pablo Fernández.",
        action: "Completa la petición.",
        stage: 1,
      },
      {
        speaker: "Alchi",
        text: "Enviaré una solicitud para cinco, el sábado a las 21:30, en el comedor. Quedará pendiente de la respuesta del equipo. ¿Confirmas?",
        action: "Pide confirmación y aclara que aún no hay reserva aceptada.",
        stage: 2,
      },
      {
        speaker: "Cliente",
        text: "Sí, gracias.",
        action: "Registra la petición en la bandeja.",
        stage: 2,
      },
      {
        speaker: "Alchi",
        text: "Solicitud enviada. El restaurante tiene que aceptarla para que quede confirmada.",
        action: "No bloquea ninguna mesa ni confirma disponibilidad.",
        stage: 3,
      },
    ],
  },
];
