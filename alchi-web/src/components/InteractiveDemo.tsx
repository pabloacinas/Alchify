"use client";

import React, { useState, useEffect } from "react";
import { Play, Pause, RotateCcw, MessageCircle, Clock, PhoneCall } from "lucide-react";

interface DialogueLine {
  speaker: "CLIENTE" | "ALCHI";
  time: string;
  text: string;
  delayMs: number;
  triggerEvent?: string;
}

interface DemoScenario {
  id: string;
  title: string;
  subtitle: string;
  caller: string;
  phone: string;
  targetTable: string;
  dialogue: DialogueLine[];
}

// Data structure prepared to scale with additional scenarios without UI refactoring
const defaultScenarios: DemoScenario[] = [
  {
    id: "dinner-4pax",
    title: "Reserva para viernes noche con consulta de alérgenos",
    subtitle: "Gestión en tiempo real por teléfono con envío de confirmación por WhatsApp",
    caller: "Marcos Villa (Teléfono móvil)",
    phone: "+34 654 ••• 912",
    targetTable: "Mesa 5 · Salón Principal (4 comensales · Viernes 21:30h)",
    dialogue: [
      {
        speaker: "CLIENTE",
        time: "00:02",
        text: "Buenas tardes, llamaba para ver si tenéis mesa para cenar este viernes por la noche para un grupo de 4 personas.",
        delayMs: 500,
        triggerEvent: "INICIANDO_CONSULTA",
      },
      {
        speaker: "ALCHI",
        time: "00:06",
        text: "¡Buenas tardes! Encantada de atenderle. Déjeme comprobar nuestro libro digital para el viernes... Sí, disponemos de una mesa libre en el salón principal a las 21:30h. ¿Les vendría bien esa hora?",
        delayMs: 4000,
        triggerEvent: "MESA_LOCALIZADA",
      },
      {
        speaker: "CLIENTE",
        time: "00:15",
        text: "Sí, a las 21:30 está perfecto. Por cierto, ¿tenéis opciones sin gluten en la carta? Es para una persona del grupo.",
        delayMs: 9000,
        triggerEvent: "CONSULTA_GASTRONOMICA",
      },
      {
        speaker: "ALCHI",
        time: "00:20",
        text: "¡Sí, por supuesto! Contamos con platos aptos para celíacos identificados en la carta y preparamos cada ración con estricto control en cocina. Para reservar la mesa a las 21:30h, ¿a qué nombre la dejamos?",
        delayMs: 15000,
        triggerEvent: "PIDIENDO_DATOS",
      },
      {
        speaker: "CLIENTE",
        time: "00:27",
        text: "A nombre de Marcos Villa, por favor.",
        delayMs: 21000,
        triggerEvent: "CONFIRMANDO_RESERVA",
      },
      {
        speaker: "ALCHI",
        time: "00:30",
        text: "Estupendo, Marcos. Su reserva está ya anotada para 4 personas este viernes a las 21:30h. En unos instantes recibirá un mensaje con la confirmación por WhatsApp. ¡Muchas gracias y hasta el viernes!",
        delayMs: 26000,
        triggerEvent: "WHATSAPP_ENVIADO",
      },
    ],
  },
];

export default function InteractiveDemo() {
  const [activeScenarioIdx] = useState(0);
  const scenario = defaultScenarios[activeScenarioIdx];

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentLineIndex, setCurrentLineIndex] = useState(-1);
  const [simulatedStatus, setSimulatedStatus] = useState("Esperando inicio de la reproducción...");
  const [whatsappSent, setWhatsappSent] = useState(false);

  useEffect(() => {
    let timers: NodeJS.Timeout[] = [];

    if (isPlaying) {
      setCurrentLineIndex(-1);
      setWhatsappSent(false);
      setSimulatedStatus("Llamada conectada en línea de reservas...");

      scenario.dialogue.forEach((line, idx) => {
        const t = setTimeout(() => {
          setCurrentLineIndex(idx);
          if (line.triggerEvent === "MESA_LOCALIZADA") setSimulatedStatus("Disponibilidad comprobada en sistema · Mesa 5 seleccionada");
          if (line.triggerEvent === "CONSULTA_GASTRONOMICA") setSimulatedStatus("Consultando carta de alérgenos y platos sin gluten...");
          if (line.triggerEvent === "CONFIRMANDO_RESERVA") setSimulatedStatus("Anotando nombre y bloqueando turno en el libro...");
          if (line.triggerEvent === "WHATSAPP_ENVIADO") {
            setSimulatedStatus("Reserva confirmada y mensaje enviado al teléfono");
            setWhatsappSent(true);
            setIsPlaying(false);
          }
        }, line.delayMs);
        timers.push(t);
      });
    }

    return () => {
      timers.forEach((t) => clearTimeout(t));
    };
  }, [isPlaying, scenario]);

  const handleReset = () => {
    setIsPlaying(false);
    setCurrentLineIndex(-1);
    setWhatsappSent(false);
    setSimulatedStatus("Esperando inicio de la reproducción...");
  };

  return (
    <section id="demostracion" className="py-24 sm:py-32 bg-[#121216] text-stone-100 border-b border-amber-500/10 relative overflow-hidden">
      
      {/* Ambient background glow */}
      <div className="absolute top-1/2 left-1/4 w-[600px] h-[600px] bg-amber-600/10 rounded-full blur-[150px] pointer-events-none -translate-y-1/2" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        
        {/* Section Header (No kicker above title) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-100 leading-tight">
            Escucha cómo Alchi convierte una llamada en <span className="text-amber-500">una reserva confirmada</span>
          </h2>
          <p className="text-stone-400 text-base sm:text-lg leading-relaxed pt-2">
            Reproduce el audio en tiempo real para observar cómo el sistema dialoga, consulta la carta, asigna la mesa y envía la confirmación de forma coordinada.
          </p>
        </div>

        {/* Interactive Player Console */}
        <div className="bg-stone-900/90 rounded-3xl border border-stone-800 shadow-2xl p-6 sm:p-10 max-w-5xl mx-auto space-y-8">
          
          {/* Controls Header */}
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-6 border-b border-stone-800 pb-6">
            <div>
              <h3 className="font-['Outfit'] text-2xl font-bold text-stone-100">
                {scenario.title}
              </h3>
              <span className="text-xs text-stone-400 font-medium block mt-1">
                {scenario.subtitle}
              </span>
            </div>

            <div className="flex items-center gap-3 w-full md:w-auto justify-end">
              <button
                onClick={() => setIsPlaying(!isPlaying)}
                className={`flex-1 md:flex-none inline-flex items-center justify-center gap-3 font-bold px-7 py-3 rounded-full transition-all duration-200 text-sm ${
                  isPlaying 
                    ? "bg-amber-500/20 text-amber-300 border border-amber-500/50"
                    : "bg-amber-500 hover:bg-amber-400 text-stone-950 shadow-md"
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
                    <span>Reproducir llamada real</span>
                  </>
                )}
              </button>

              <button
                onClick={handleReset}
                title="Reiniciar conversación"
                className="p-3 bg-stone-800 hover:bg-stone-700 text-stone-300 rounded-full border border-stone-700 transition-colors"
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
                  <div className="flex items-center gap-2 text-stone-400">
                    <PhoneCall className="w-3.5 h-3.5 text-amber-500" />
                    <span>Llamada entrante: {scenario.caller}</span>
                  </div>
                  <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${isPlaying ? "bg-amber-500/20 text-amber-300" : "bg-stone-800 text-stone-400"}`}>
                    {isPlaying ? "En Reproducción" : "Pausado"}
                  </span>
                </div>

                <div className="h-14 flex items-center justify-between gap-1 px-2 py-1 bg-[#0c0c0e] rounded-xl border border-stone-900">
                  {[...Array(35)].map((_, i) => (
                    <span
                      key={i}
                      className={`w-1.5 rounded-full transition-all duration-300 ${
                        isPlaying
                          ? `bg-amber-500 animate-waveform-${(i % 6) + 1}`
                          : "bg-stone-800 h-3"
                      }`}
                      style={{ height: isPlaying ? `${Math.max(15, Math.sin(i * 0.4) * 70 + 30)}%` : "12px" }}
                    />
                  ))}
                </div>
              </div>

              {/* Dialogue Transcript */}
              <div className="bg-stone-950/80 rounded-2xl border border-stone-800 p-5 space-y-4 max-h-[400px] overflow-y-auto custom-scrollbar">
                <h4 className="text-xs uppercase font-bold text-stone-400 pb-2 border-b border-stone-800/80">
                  Transcripción en directo de la llamada
                </h4>

                {currentLineIndex === -1 ? (
                  <div className="py-12 text-center text-stone-500 text-sm">
                    Pulsa &ldquo;Reproducir llamada real&rdquo; para iniciar el diálogo telefónico con el comensal...
                  </div>
                ) : (
                  <div className="space-y-3.5">
                    {scenario.dialogue.slice(0, currentLineIndex + 1).map((line, idx) => (
                      <div
                        key={idx}
                        className={`p-3.5 rounded-xl border transition-all text-sm ${
                          line.speaker === "ALCHI"
                            ? "bg-amber-950/30 border-amber-500/30 text-stone-200 ml-4"
                            : "bg-stone-900 border-stone-800 text-stone-300 mr-4"
                        }`}
                      >
                        <div className="flex items-center justify-between text-xs font-semibold mb-1">
                          <span className={line.speaker === "ALCHI" ? "text-amber-400 font-bold" : "text-stone-400"}>
                            {line.speaker === "ALCHI" ? "Alchi (Asistente telefónico)" : "Cliente"}
                          </span>
                          <span className="text-stone-500 font-mono text-[11px]">{line.time}</span>
                        </div>
                        <p className="leading-relaxed font-normal">{line.text}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* System Logic & WhatsApp Status (5 cols) */}
            <div className="lg:col-span-5 space-y-5">
              
              <div className="bg-stone-950 rounded-2xl p-5 border border-stone-800 space-y-4">
                <span className="text-xs uppercase font-bold text-stone-300 block pb-2 border-b border-stone-800">
                  Respuesta del sistema de reservas
                </span>
                
                <div className="bg-stone-900 p-4 rounded-xl border border-stone-800 space-y-1.5">
                  <span className="text-xs font-semibold text-stone-400 block">Acción en el libro de sala</span>
                  <p className="text-sm font-bold text-stone-200 flex items-center gap-2">
                    <Clock className="w-4 h-4 text-amber-400 shrink-0" />
                    <span>{simulatedStatus}</span>
                  </p>
                </div>

                <div className="bg-stone-900 p-4 rounded-xl border border-stone-800 space-y-1.5">
                  <span className="text-xs font-semibold text-stone-400 block">Mesa seleccionada en turno</span>
                  <p className="text-sm font-bold text-amber-300">
                    {currentLineIndex >= 1 ? scenario.targetTable : "Esperando solicitud del cliente..."}
                  </p>
                </div>
              </div>

              {/* WhatsApp Token Display */}
              <div className={`rounded-2xl border transition-all duration-500 p-5 ${
                whatsappSent 
                  ? "bg-[#101f16] border-emerald-500/50 shadow-lg" 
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
                    <span className="text-[11px] font-bold text-emerald-400">
                      Enviado ✓
                    </span>
                  )}
                </div>

                {whatsappSent ? (
                  <div className="bg-stone-950 p-4 rounded-xl border border-emerald-700/40 space-y-2 text-xs text-stone-300">
                    <div className="font-semibold text-emerald-400 flex items-center justify-between">
                      <span>Restaurante Alchi</span>
                      <span className="text-stone-500">Envío automático</span>
                    </div>
                    <p className="text-stone-200 leading-relaxed">
                      Hola <strong>Marcos</strong>, te confirmamos que tu reserva para <strong>4 personas</strong> este <strong>Viernes a las 21:30h</strong> en el Salón Principal ha sido registrada correctamente.
                    </p>
                    <div className="pt-2 border-t border-stone-800 text-stone-400 text-[11px]">
                      Puedes responder a este mensaje en caso de tener que confirmar o cancelar tu reserva.
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-stone-500 text-center py-6 font-normal">
                    La confirmación se enviará automáticamente en cuanto Alchi finalice de anotar la mesa en el teléfono...
                  </p>
                )}
              </div>

            </div>
          </div>

        </div>

      </div>
    </section>
  );
}
