"use client";

import React, { useState, useEffect, useRef } from "react";
import { Play, Pause, RotateCcw, MessageCircle, Clock, PhoneCall, CalendarPlus, CalendarClock, CalendarX, UtensilsCrossed, Volume2, Mic } from "lucide-react";

interface DialogueLine {
  speaker: "CLIENTE" | "ALCHI";
  text: string;
  delayMs: number;
  aiMessageNumber?: number; // 1, 2, 3... mapea a /demo/[scenario_id]/[voice_id]_[aiMessageNumber].wav
  audioFile?: string; // Intervención fija del cliente: /demo/[scenario_id]/[audioFile]
  status?: string;
  triggerEvent?: "WHATSAPP_ENVIADO";
}

interface DemoScenario {
  id: string;
  category: string;
  icon: React.ReactNode;
  title: string;
  subtitle: string;
  caller: string;
  phone: string;
  targetTable: string;
  whatsappMessage: string;
  dialogue: DialogueLine[];
}

const VOCES_DEMO = [
  // Masculinas (14)
  { id: "umbriel", name: "Umbriel", gender: "Masculinas (14)", label: "Umbriel — Barítono cálido (Voz Predeterminada)" },
  { id: "charon", name: "Charon", gender: "Masculinas (14)", label: "Charon — Barítono profundo y sereno" },
  { id: "puck", name: "Puck", gender: "Masculinas (14)", label: "Puck — Tenor ágil y dinámico" },
  { id: "fenrir", name: "Fenrir", gender: "Masculinas (14)", label: "Fenrir — Barítono robusto y firme" },
  { id: "achird", name: "Achird", gender: "Masculinas (14)", label: "Achird — Registro claro y cordial" },
  { id: "algenib", name: "Algenib", gender: "Masculinas (14)", label: "Algenib — Tono pausado y profesional" },
  { id: "algieba", name: "Algieba", gender: "Masculinas (14)", label: "Algieba — Timbre joven y hospitalario" },
  { id: "alnilam", name: "Alnilam", gender: "Masculinas (14)", label: "Alnilam — Vocalización nítida y formal" },
  { id: "orus", name: "Orus", gender: "Masculinas (14)", label: "Orus — Tenor amable y cercano" },
  { id: "rasalgethi", name: "Rasalgethi", gender: "Masculinas (14)", label: "Rasalgethi — Barítono elegante y suave" },
  { id: "sadachbia", name: "Sadachbia", gender: "Masculinas (14)", label: "Sadachbia — Proyección enérgica y resolutiva" },
  { id: "sadaltager", name: "Sadaltager", gender: "Masculinas (14)", label: "Sadaltager — Timbre equilibrado y moderno" },
  { id: "schedar", name: "Schedar", gender: "Masculinas (14)", label: "Schedar — Voz sobria y distinguida" },
  { id: "zubenelgenubi", name: "Zubenelgenubi", gender: "Masculinas (14)", label: "Zubenelgenubi — Registro cálido y acogedor" },
  // Femeninas (13)
  { id: "aoede", name: "Aoede", gender: "Femeninas (13)", label: "Aoede — Soprano cálida y expresiva" },
  { id: "kore", name: "Kore", gender: "Femeninas (13)", label: "Kore — Timbre sereno y amable" },
  { id: "leda", name: "Leda", gender: "Femeninas (13)", label: "Leda — Voz elegante y distinguida" },
  { id: "achernar", name: "Achernar", gender: "Femeninas (13)", label: "Achernar — Registro nítido y hospitalario" },
  { id: "callirrhoe", name: "Callirrhoe", gender: "Femeninas (13)", label: "Callirrhoe — Tono fresco y dinámico" },
  { id: "despina", name: "Despina", gender: "Femeninas (13)", label: "Despina — Proyección suave y cercana" },
  { id: "erinome", name: "Erinome", gender: "Femeninas (13)", label: "Erinome — Vocalización clara y ejecutiva" },
  { id: "gacrux", name: "Gacrux", gender: "Femeninas (13)", label: "Gacrux — Timbre equilibrado y versátil" },
  { id: "laomedeia", name: "Laomedeia", gender: "Femeninas (13)", label: "Laomedeia — Voz melodiosa y acogedora" },
  { id: "pulcherrima", name: "Pulcherrima", gender: "Femeninas (13)", label: "Pulcherrima — Registro brillante y moderno" },
  { id: "sulafat", name: "Sulafat", gender: "Femeninas (13)", label: "Sulafat — Tono resolutivo y amable" },
  { id: "vindemiatrix", name: "Vindemiatrix", gender: "Femeninas (13)", label: "Vindemiatrix — Proyección sobria y formal" },
  { id: "zephyr", name: "Zephyr", gender: "Femeninas (13)", label: "Zephyr — Voz ágil, joven y natural" },
];

const demoScenarios: DemoScenario[] = [
  {
    id: "crear-reserva",
    category: "Crear Reserva (Por defecto)",
    icon: <CalendarPlus className="w-4 h-4 text-amber-400" />,
    title: "Creación directa de nueva reserva en tiempo real",
    subtitle: "Diálogo natural con voz real de Alchi, comprobación en base de datos nativa y envío de resguardo por WhatsApp",
    caller: "Pedro (Teléfono móvil)",
    phone: "+34 684 ••• 443",
    targetTable: "Mesa 4 · Salón Principal (4 comensales · Miércoles 22:30h)",
    whatsappMessage: `Hola Pedro. Confirmamos la reserva que solicitaste en Alchi Burger.\nFecha de la reserva: 05/08/2026\nHora: 22:30\nNúmero de personas: 4\nCódigo de reserva: 0785\nPara cancelar esta reserva, responde CANCELAR.`,
    dialogue: [
      {
        speaker: "ALCHI",
        text: "¡Hola! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?",
        delayMs: 200,
        aiMessageNumber: 1,
        status: "Llamada conectada · Saludo acústico inicial emitido",
      },
      {
        speaker: "CLIENTE",
        text: "Hola, buenas. Mira quería reservar para cenar el miércoles.",
        delayMs: 4200,
        audioFile: "cliente_1.wav",
        status: "Detectada intención de nueva reserva gastronómica",
      },
      {
        speaker: "ALCHI",
        text: "¿Para qué hora y cuántas personas sería?",
        delayMs: 8500,
        aiMessageNumber: 2,
        status: "Solicitando parámetros con voz en directo de fecha, turno y aforo",
      },
      {
        speaker: "CLIENTE",
        text: "¿Podría ser para las 10:30 de la noche para cuatro personas?",
        delayMs: 11700,
        audioFile: "cliente_2.wav",
        status: "Consultando disponibilidad nativa: 4 personas · 22:30h...",
      },
      {
        speaker: "ALCHI",
        text: "Perfecto, sí hay disponibilidad en el salón principal. ¿A nombre de quién ponemos la reserva y qué teléfono de contacto tiene?",
        delayMs: 16500,
        aiMessageNumber: 3,
        status: "Disponibilidad confirmada verbalmente · Solicitando datos de registro",
      },
      {
        speaker: "CLIENTE",
        text: "A nombre de Pedro y el teléfono es el 684 633 443.",
        delayMs: 24000,
        audioFile: "cliente_3.wav",
        status: "Capturadas variables: Pedro (+34 684633443)...",
      },
      {
        speaker: "ALCHI",
        text: "Para confirmar, sería una reserva para cuatro personas el miércoles 5 de agosto a las 22:30, a nombre de Pedro con el teléfono 684 633 443. ¿Es correcto?",
        delayMs: 29500,
        aiMessageNumber: 4,
        status: "Solicitando confirmación verbal antes de inscribir en libro",
      },
      {
        speaker: "CLIENTE",
        text: "Sí, es correcto.",
        delayMs: 42800,
        audioFile: "cliente_4.wav",
        status: "Ejecutando herramienta crear_reserva() · Generando código 0785...",
      },
      {
        speaker: "ALCHI",
        text: "Estupendo, tu reserva queda confirmada y te acabamos de enviar un resguardo y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!",
        delayMs: 46000,
        aiMessageNumber: 5,
        status: "Reserva registrada con éxito · Código 0785 emitido",
        triggerEvent: "WHATSAPP_ENVIADO",
      },
    ],
  },
  {
    id: "modificar-reserva",
    category: "Modificar Reserva",
    icon: <CalendarClock className="w-4 h-4 text-amber-400" />,
    title: "Modificación instantánea de aforo en reserva existente",
    subtitle: "Búsqueda en el libro por nombre, validación de mesa ampliada y actualización sin intervention del personal",
    caller: "Javier (Teléfono móvil)",
    phone: "+34 684 ••• 443",
    targetTable: "Mesa 12 · Salón Principal (8 comensales · Viernes 21:00h - Modificado)",
    whatsappMessage: `Hola Javier. Confirmamos la modificación de la reserva que solicitaste en Alchi Burger.\nFecha de la reserva: 07/08/2026\nHora: 21:00\nNúmero de personas: 8\nCódigo de reserva: 7245\nPara cancelar esta reserva, responde CANCELAR.`,
    dialogue: [
      {
        speaker: "ALCHI",
        text: "¡Hola! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?",
        delayMs: 200,
        aiMessageNumber: 1,
        status: "Llamada conectada en línea de reservas...",
      },
      {
        speaker: "CLIENTE",
        text: "Hola, buenas. Tenía una reserva a nombre de Javier este viernes.",
        delayMs: 4200,
        audioFile: "cliente_1.wav",
        status: "Ejecutando consulta en base de datos para 'Javier'...",
      },
      {
        speaker: "ALCHI",
        text: "¡Hola, Javier! Sí, veo en el sistema una reserva para ustedes de 5 personas este viernes a las 21:00h. ¿Es correcto?",
        delayMs: 9500,
        aiMessageNumber: 2,
        status: "Reserva localizada: ID 212 (5 comensales · Viernes 21:00h)",
      },
      {
        speaker: "CLIENTE",
        text: "Sí, es correcto. Mira, te dije que íbamos cinco, pero al final vamos a ir ocho. ¿Podría ser?",
        delayMs: 17500,
        audioFile: "cliente_2.wav",
        status: "Comprobando viabilidad para ampliación a 8 comensales...",
      },
      {
        speaker: "ALCHI",
        text: "De acuerdo, he verificado la disponibilidad y he modificado la reserva para 8 personas a las 21:00h. Recibirás un nuevo comprobante en tu móvil. ¿Sería todo?",
        delayMs: 24000,
        aiMessageNumber: 3,
        status: "Reasignado a Mesa 12 · Resguardo actualizado enviado",
        triggerEvent: "WHATSAPP_ENVIADO",
      },
      {
        speaker: "CLIENTE",
        text: "Sí, eso es todo. ¡Muchísimas gracias!",
        delayMs: 34500,
        audioFile: "cliente_3.wav",
        status: "Modificación finalizada · Libro digital actualizado en tiempo real",
      },
    ],
  },
  {
    id: "cancelar-reserva",
    category: "Cancelar Reserva",
    icon: <CalendarX className="w-4 h-4 text-amber-400" />,
    title: "Cancelación por voz y liberación instantánea de mesa",
    subtitle: "Localización precisa en el libro digital, confirmación de seguridad y liberación automática de la mesa para el restaurante",
    caller: "Pedro (Teléfono móvil)",
    phone: "+34 684 ••• 443",
    targetTable: "Mesa 4 · LIBERADA (Espacio devuelto a disponibilidad)",
    whatsappMessage: "🚫 Reserva cancelada. Si cambias de opinión, llámanos para hacer una nueva reserva. ¡Hasta pronto!",
    dialogue: [
      {
        speaker: "ALCHI",
        text: "¡Hola! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?",
        delayMs: 200,
        aiMessageNumber: 1,
        status: "Llamada conectada en línea de reservas...",
      },
      {
        speaker: "CLIENTE",
        text: "Hola, buenas tardes, mira, tenía una reserva para el miércoles a nombre de Pedro. Era porque la quería cancelar.",
        delayMs: 4200,
        audioFile: "cliente_1.wav",
        status: "Consultando reserva para 'Pedro' el Miércoles...",
      },
      {
        speaker: "ALCHI",
        text: "Perfecto, he encontrado una reserva para Pedro el miércoles a las 22:30h para 4 personas. ¿Confirmas que quieres proceder con la cancelación?",
        delayMs: 10500,
        aiMessageNumber: 2,
        status: "Reserva ID 211 localizada · Solicitando confirmación de seguridad",
      },
      {
        speaker: "CLIENTE",
        text: "Sí, es esa, cancelada.",
        delayMs: 20200,
        audioFile: "cliente_2.wav",
        status: "Ejecutando cancelación · Liberando mesa en tiempo real...",
      },
      {
        speaker: "ALCHI",
        text: "Tu reserva ha sido cancelada correctamente y la mesa queda libre en el sistema. ¡Gracias por avisar con antelación y hasta pronto!",
        delayMs: 24000,
        aiMessageNumber: 3,
        status: "Mesa 4 liberada en el libro digital · Confirmación enviada",
        triggerEvent: "WHATSAPP_ENVIADO",
      },
    ],
  },
  {
    id: "consultas-carta",
    category: "Consultas de Carta y Local",
    icon: <UtensilsCrossed className="w-4 h-4 text-amber-400" />,
    title: "Resolución fluida de dudas sobre horarios, carta y alérgenos",
    subtitle: "Consultas resueltas en tiempo real consultando el PDF de la carta oficial inyectado en el contexto del modelo, sin requerir intervención humana",
    caller: "Elena (Teléfono móvil)",
    phone: "+34 699 ••• 104",
    targetTable: "Consulta de carta oficial (PDF inyectado) · Sin alteración en reservas de sala",
    whatsappMessage: "",
    dialogue: [
      {
        speaker: "ALCHI",
        text: "¡Hola! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?",
        delayMs: 200,
        aiMessageNumber: 1,
        status: "Llamada conectada en línea de atención...",
      },
      {
        speaker: "CLIENTE",
        text: "Hola, buenas. Quería saber si hoy tenéis abierta la terraza y hasta qué hora tenéis operativa la cocina por la noche.",
        delayMs: 4500,
        audioFile: "cliente_1.wav",
        status: "Consultando parámetros del local: terraza y horarios...",
      },
      {
        speaker: "ALCHI",
        text: "¡Buenas! Sí, hoy disponemos de mesas habilitadas y climatizadas en terraza. La cocina permanece operativa de forma ininterrumpida hasta las 23:30h. ¿Deseabas reservar o tienes alguna duda más?",
        delayMs: 11500,
        aiMessageNumber: 2,
        status: "Información operativa entregada con precisión y calidez hospitalaria",
      },
      {
        speaker: "CLIENTE",
        text: "¡Qué bien! Y una duda rápida sobre la carta: ¿disponéis de pan sin gluten para las hamburguesas y alguna opción vegetariana?",
        delayMs: 25000,
        audioFile: "cliente_2.wav",
        status: "Consultando carta y alérgenos en el PDF inyectado al modelo...",
      },
      {
        speaker: "ALCHI",
        text: "¡Sí, por supuesto! Todas nuestras hamburguesas pueden servirse en pan artesano sin gluten libre de trazas y además disponemos de tres opciones plant-based exquisitas en nuestra carta. ¿Te interesaría reservar mesa o tienes alguna otra duda?",
        delayMs: 32500,
        aiMessageNumber: 3,
        status: "Información gastronómica extraída con precisión del PDF real de la carta",
      },
      {
        speaker: "CLIENTE",
        text: "¡Ay, qué maravilla! Con eso es suficiente, era para organizarnos. Muchísimas gracias por todo, nos vemos esta noche.",
        delayMs: 47000,
        audioFile: "cliente_3.wav",
        status: "Consulta resuelta con éxito · Camareros 100% concentrados en sala",
      },
      {
        speaker: "ALCHI",
        text: "¡Un placer atenderte, Elena! Muchísimas gracias por contactar con Alchi Burger y feliz tarde.",
        delayMs: 54500,
        aiMessageNumber: 4,
        status: "Llamada informativa finalizada cordialmente",
      },
    ],
  },
];

export default function InteractiveDemo() {
  const [activeScenarioIdx, setActiveScenarioIdx] = useState(0);
  const scenario = demoScenarios[activeScenarioIdx];

  const [selectedVoiceId, setSelectedVoiceId] = useState<string>("umbriel");
  const currentVoiceObj = VOCES_DEMO.find(v => v.id === selectedVoiceId) || VOCES_DEMO[0];

  const [isPlaying, setIsPlaying] = useState(false);
  const [elapsedMs, setElapsedMs] = useState(0);

  const chatContainerRef = useRef<HTMLDivElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const lastAudioLineIndexRef = useRef<number>(-1);

  const handleSelectScenario = (idx: number) => {
    setIsPlaying(false);
    setActiveScenarioIdx(idx);
    setElapsedMs(0);
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    lastAudioLineIndexRef.current = -1;
  };

  const handleReset = () => {
    setIsPlaying(false);
    setElapsedMs(0);
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    lastAudioLineIndexRef.current = -1;
  };

  const handleVoiceChange = (newVoiceId: string) => {
    setSelectedVoiceId(newVoiceId);
    if (isPlaying) {
      handleReset();
    }
  };

  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (isPlaying) {
      interval = setInterval(() => {
        setElapsedMs((prev) => {
          const next = prev + 100;
          const maxDelay = scenario.dialogue[scenario.dialogue.length - 1].delayMs + 6500;
          if (next >= maxDelay) {
            setIsPlaying(false);
            return maxDelay;
          }
          return next;
        });
      }, 100);
    }
    return () => clearInterval(interval);
  }, [isPlaying, scenario]);

  // Derive active state from elapsed time
  let currentLineIndex = -1;
  for (let i = scenario.dialogue.length - 1; i >= 0; i--) {
    if (elapsedMs >= scenario.dialogue[i].delayMs) {
      currentLineIndex = i;
      break;
    }
  }

  // Sincronización de audio con la voz seleccionada
  useEffect(() => {
    if (!isPlaying) {
      if (audioRef.current && !audioRef.current.paused) {
        audioRef.current.pause();
      }
      return;
    }

    if (currentLineIndex !== -1 && currentLineIndex !== lastAudioLineIndexRef.current) {
      lastAudioLineIndexRef.current = currentLineIndex;
      const currentLine = scenario.dialogue[currentLineIndex];
      
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      }

      if (currentLine.aiMessageNumber || currentLine.audioFile) {
        const dynamicUrl = currentLine.aiMessageNumber
          ? `/demo/${scenario.id}/${selectedVoiceId}_${currentLine.aiMessageNumber}.wav`
          : `/demo/${scenario.id}/${currentLine.audioFile}`;
        const audio = new Audio(dynamicUrl);
        audioRef.current = audio;
        audio.play().catch((err) => console.error(`Error reproduciendo ${dynamicUrl}:`, err));
      }
    } else if (isPlaying && currentLineIndex !== -1 && currentLineIndex === lastAudioLineIndexRef.current) {
      if (audioRef.current && audioRef.current.paused) {
        audioRef.current.play().catch(() => {});
      }
    }
  }, [isPlaying, currentLineIndex, scenario, selectedVoiceId]);

  useEffect(() => {
    if (currentLineIndex !== -1 && chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [currentLineIndex]);

  let simulatedStatus = "Esperando inicio de la reproducción...";
  if (elapsedMs > 0 && currentLineIndex === -1) {
    simulatedStatus = `Conectando con el asistente Alchi (Voz: ${currentVoiceObj.name})...`;
  } else if (currentLineIndex >= 0) {
    simulatedStatus = scenario.dialogue[currentLineIndex].status || "Llamada telefónica en curso...";
    const maxDelay = scenario.dialogue[scenario.dialogue.length - 1].delayMs + 6500;
    if (elapsedMs >= maxDelay) {
      simulatedStatus = "Llamada completada con éxito · Sistema listo";
    }
  }

  const whatsappSent = scenario.dialogue.some(
    (line) => line.triggerEvent === "WHATSAPP_ENVIADO" && elapsedMs >= line.delayMs
  );

  return (
    <section id="demo-llamada" className="py-24 sm:py-32 bg-[#121216] text-stone-100 border-b border-amber-500/10 relative overflow-hidden">
      
      {/* Ambient background glow */}
      <div className="absolute top-1/2 left-1/4 w-[600px] h-[600px] bg-amber-600/10 rounded-full blur-[150px] pointer-events-none -translate-y-1/2" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-14">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-100 leading-tight">
            Escucha cómo el asistente Alchi convierte una llamada en <span className="text-amber-500">acciones en tiempo real</span>
          </h2>
          <p className="text-stone-300 text-base sm:text-lg leading-relaxed pt-2">
            Elige tu caso de uso preferido, selecciona cualquiera de las <strong className="text-stone-100 font-semibold">27 voces masculinas y femeninas</strong> y reproduce la llamada para escuchar la conversación sincronizada en directo.
          </p>
        </div>

        {/* Paso 1: Scenario Selector Tabs */}
        <div className="max-w-5xl mx-auto mb-6">
          <div className="flex flex-wrap items-center justify-center gap-2.5 sm:gap-3">
            {demoScenarios.map((sc, idx) => {
              const isSelected = activeScenarioIdx === idx;
              return (
                <button
                  key={sc.id}
                  onClick={() => handleSelectScenario(idx)}
                  className={`px-4 sm:px-5 py-3 rounded-full text-xs sm:text-sm font-bold transition-all duration-200 flex items-center gap-2.5 shadow-md ${
                    isSelected
                      ? "bg-amber-500 text-amber-950 shadow-amber-500/20 scale-[1.02] border border-amber-400"
                      : "bg-stone-900/90 text-stone-300 hover:bg-stone-800 hover:text-stone-100 border border-stone-700/80"
                  }`}
                >
                  {sc.icon}
                  <span>{sc.category}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Paso 2: Barra de Configuración de Voz del Asistente */}
        <div className="max-w-5xl mx-auto mb-8 bg-[#0c0c0e] border border-stone-800/90 rounded-2xl px-6 py-4 shadow-lg flex flex-col sm:flex-row items-center justify-between gap-4 transition-all hover:border-stone-700">
          <div className="flex items-center gap-3.5 w-full sm:w-auto">
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400 shrink-0 shadow-inner">
              <Mic className="w-5 h-5 animate-pulse" />
            </div>
            <div>
              <span className="text-xs font-semibold text-stone-400 block uppercase tracking-wide">
                Voz Activa para la Llamada
              </span>
              <span className="text-sm font-bold text-white flex items-center gap-1.5 mt-0.5">
                <span>{currentVoiceObj.name}</span>
                <span className="text-stone-400 font-normal">· {currentVoiceObj.gender}</span>
              </span>
            </div>
          </div>

          <div className="w-full sm:w-auto flex items-center gap-2.5">
            <span className="text-xs font-bold text-stone-400 hidden lg:inline whitespace-nowrap">
              Cambiar timbre:
            </span>
            <select
              value={selectedVoiceId}
              onChange={(e) => handleVoiceChange(e.target.value)}
              aria-label="Selector de voz del asistente"
              className="w-full sm:w-auto bg-stone-900 text-stone-100 border border-stone-700 font-semibold text-xs sm:text-sm px-4 py-2.5 rounded-xl focus:outline-none focus:ring-2 focus:ring-amber-500/50 cursor-pointer shadow-inner hover:bg-stone-800 transition-colors"
            >
              <optgroup label="Voces Masculinas (14)" className="bg-stone-950 text-stone-300 font-bold">
                {VOCES_DEMO.filter(v => v.gender.startsWith("Masculinas")).map(v => (
                  <option key={v.id} value={v.id} className="bg-stone-950 text-stone-100 font-normal">
                    {v.label}
                  </option>
                ))}
              </optgroup>
              <optgroup label="Voces Femeninas (13)" className="bg-stone-950 text-stone-300 font-bold">
                {VOCES_DEMO.filter(v => v.gender.startsWith("Femeninas")).map(v => (
                  <option key={v.id} value={v.id} className="bg-stone-950 text-stone-100 font-normal">
                    {v.label}
                  </option>
                ))}
              </optgroup>
            </select>
          </div>
        </div>

        {/* Interactive Player Console */}
        <div className="bg-stone-900/90 rounded-3xl border border-stone-800 shadow-2xl p-6 sm:p-10 max-w-5xl mx-auto space-y-8">
          
          {/* Controls Header (Limpio y Despejado) */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6 border-b border-stone-800 pb-6">
            <div>
              <h3 className="font-['Outfit'] text-xl sm:text-2xl font-bold text-stone-100">
                {scenario.title}
              </h3>
              <span className="text-xs sm:text-sm text-stone-400 font-medium block mt-1">
                {scenario.subtitle}
              </span>
            </div>

            <div className="flex items-center gap-3 w-full sm:w-auto justify-end">
              <button
                onClick={() => setIsPlaying(!isPlaying)}
                className={`flex-1 sm:flex-none inline-flex items-center justify-center gap-2.5 font-bold px-8 py-3.5 rounded-full transition-all duration-200 text-sm shadow-xl ${
                  isPlaying 
                    ? "bg-amber-500/20 text-amber-300 border border-amber-500/50"
                    : "bg-amber-500 hover:bg-amber-400 text-amber-950 shadow-amber-900/30 hover:scale-[1.02]"
                }`}
              >
                {isPlaying ? (
                  <>
                    <Pause className="w-4 h-4 fill-current" />
                    <span>Pausar reproducción</span>
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 fill-current" />
                    <span>{elapsedMs > 0 && currentLineIndex !== -1 ? "Reanudar llamada" : "Reproducir llamada en directo"}</span>
                  </>
                )}
              </button>

              <button
                onClick={handleReset}
                title="Reiniciar conversación"
                className="p-3.5 bg-stone-800 hover:bg-stone-700 text-stone-300 rounded-full border border-stone-700 transition-colors shrink-0"
                aria-label="Reiniciar conversación"
              >
                <RotateCcw className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Player Display Columns */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            
            {/* Dialogue Stream (7 cols) */}
            <div className="lg:col-span-7 space-y-5">
              
              {/* Audio Visualizer */}
              <div className="bg-stone-950 rounded-2xl p-5 border border-stone-800 space-y-4">
                <div className="flex items-center justify-between text-xs font-mono">
                  <div className="flex items-center gap-2 text-stone-300">
                    <PhoneCall className="w-3.5 h-3.5 text-amber-500 animate-pulse" />
                    <span className="font-semibold">Llamada en curso: {scenario.caller}</span>
                  </div>
                  <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${isPlaying ? "bg-amber-500/20 text-amber-300 border border-amber-500/40" : "bg-stone-800 text-white"}`}>
                    {isPlaying ? `Voz Activa (${currentVoiceObj.name})` : "Pausado"}
                  </span>
                </div>

                <div className="h-14 flex items-center justify-between gap-1 px-3 py-2 bg-[#0c0c0e] rounded-xl border border-stone-900">
                  {[...Array(32)].map((_, i) => (
                    <span
                      key={i}
                      className={`w-1.5 rounded-full transition-all duration-300 ${
                        isPlaying
                          ? "bg-amber-400 animate-[pulse_0.5s_ease-in-out_infinite_alternate]"
                          : "bg-stone-800 h-3"
                      }`}
                      style={{
                        height: isPlaying ? `${Math.max(12, ((i * 17) % 80) + 15)}%` : "12px",
                        animationDelay: `${(i * 0.05) % 0.6}s`
                      }}
                    />
                  ))}
                </div>
              </div>

              {/* Dialogue Transcript */}
              <div ref={chatContainerRef} className="bg-stone-950/80 rounded-2xl border border-stone-800 p-5 space-y-4 max-h-[440px] overflow-y-auto custom-scrollbar">
                <h4 className="text-xs uppercase font-bold text-stone-400 pb-2 border-b border-stone-800/80 flex items-center justify-between">
                  <span>Transcripción y audio en directo</span>
                  <span className="text-stone-500 font-normal lowercase">{scenario.phone}</span>
                </h4>

                {currentLineIndex === -1 ? (
                  <div className="py-14 text-center text-stone-400 text-sm">
                    Pulsa <strong className="text-amber-400 font-semibold">Reproducir llamada en directo</strong> para escuchar al asistente con la voz <strong className="text-white">{currentVoiceObj.name}</strong>...
                  </div>
                ) : (
                  <div className="space-y-3.5">
                    {scenario.dialogue.slice(0, currentLineIndex + 1).map((line, idx) => {
                      const isCurrentlyPlayingThisLine = isPlaying && idx === currentLineIndex && line.speaker === "ALCHI";
                      return (
                        <div
                          key={idx}
                          className={`p-4 rounded-2xl border transition-all duration-300 text-sm ${
                            line.speaker === "ALCHI"
                              ? isCurrentlyPlayingThisLine
                                ? "bg-amber-950/50 border-amber-400 text-white ml-4 shadow-lg shadow-amber-950/50 ring-1 ring-amber-500/30"
                                : "bg-amber-950/20 border-amber-500/30 text-amber-100 ml-4"
                              : "bg-stone-900 border-stone-800 text-stone-200 mr-4"
                          }`}
                        >
                          <div className="text-xs font-semibold mb-1.5 flex items-center justify-between">
                            <span className={line.speaker === "ALCHI" ? "text-amber-400 font-bold flex items-center gap-1.5" : "text-stone-400 font-semibold"}>
                              {line.speaker === "ALCHI" ? (
                                <>
                                  <Volume2 className={`w-3.5 h-3.5 ${isCurrentlyPlayingThisLine ? "text-amber-400 animate-pulse" : "text-amber-500/70"}`} />
                                  <span>Alchi (Voz {currentVoiceObj.name})</span>
                                </>
                              ) : (
                                "Cliente (Silencio · Solo lectura)"
                              )}
                            </span>
                            {isCurrentlyPlayingThisLine && (
                              <span className="text-[11px] font-mono text-amber-300 bg-amber-500/20 px-2 py-0.5 rounded-full border border-amber-500/30 animate-pulse">
                                🔊 Hablando...
                              </span>
                            )}
                          </div>
                          <p className="leading-relaxed font-normal text-base">{line.text}</p>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            {/* System Logic & WhatsApp Status (5 cols) */}
            <div className="lg:col-span-5 space-y-5">
              
              <div className="bg-stone-950 rounded-2xl p-5 border border-stone-800 space-y-4">
                <span className="text-xs uppercase font-bold text-stone-300 block pb-2 border-b border-stone-800">
                  Respuesta del sistema en tiempo real
                </span>
                
                <div className="bg-stone-900 p-4 rounded-xl border border-stone-800 space-y-1.5">
                  <span className="text-xs font-semibold text-stone-400 block">Acción en el libro de sala</span>
                  <p className="text-sm font-bold text-stone-200 flex items-center gap-2">
                    <Clock className="w-4 h-4 text-amber-400 shrink-0" />
                    <span>{simulatedStatus}</span>
                  </p>
                </div>

                <div className="bg-stone-900 p-4 rounded-xl border border-stone-800 space-y-1.5">
                  <span className="text-xs font-semibold text-stone-400 block">Estado en libro digital / mesa</span>
                  <p className="text-sm font-bold text-amber-300">
                    {currentLineIndex >= 1 ? scenario.targetTable : "Esperando desarrollo del diálogo..."}
                  </p>
                </div>
              </div>

              {/* WhatsApp Token Display */}
              {scenario.id !== "consultas-carta" && (
                <div className={`rounded-2xl border transition-all duration-500 p-5 ${
                  whatsappSent 
                    ? "bg-[#101f16] border-emerald-500/50 shadow-xl" 
                    : "bg-stone-950/70 border-stone-800 opacity-70"
                }`}>
                  <div className="flex items-center justify-between pb-3 border-b border-stone-800 mb-4">
                    <div className="flex items-center gap-2">
                      <MessageCircle className={`w-5 h-5 ${whatsappSent ? "text-emerald-400" : "text-stone-500"}`} />
                      <span className="text-xs font-bold text-stone-200">
                        Notificación automática por WhatsApp
                      </span>
                    </div>
                    {whatsappSent && (
                      <span className="text-[11px] font-bold text-emerald-400 bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-700/60">
                        Enviado ✓
                      </span>
                    )}
                  </div>

                  {whatsappSent ? (
                    <div className="bg-stone-950 p-4 rounded-xl border border-emerald-700/40 space-y-3 text-xs text-stone-300 transition-all duration-300">
                      <div className="font-semibold text-emerald-400 flex items-center justify-between border-b border-stone-800/80 pb-2">
                        <span>Restaurante Alchi Burger</span>
                        <span className="text-stone-400 text-[11px]">Envío instantáneo</span>
                      </div>
                      <p className="text-stone-200 leading-relaxed font-mono text-[13px] whitespace-pre-line bg-black/40 p-3 rounded-lg border border-stone-800/60">
                        {scenario.whatsappMessage}
                      </p>
                      <div className="pt-1.5 border-t border-stone-800 text-stone-400 text-[11px]">
                        Mensaje de confirmación enviado automáticamente al finalizar la transacción por voz.
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs text-stone-400 text-center py-6 font-normal">
                      El resguardo con los datos de la reserva se enviará automáticamente al teléfono del cliente en el momento oportuno del diálogo...
                    </p>
                  )}
                </div>
              )}

            </div>
          </div>

        </div>

      </div>
    </section>
  );
}
