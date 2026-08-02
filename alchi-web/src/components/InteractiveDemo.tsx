"use client";

import React, { useState, useEffect } from "react";
import { Play, Pause, Volume2, RotateCcw, MessageCircle, CalendarCheck, Check, Sparkles, PhoneCall, ShieldAlert, Clock } from "lucide-react";

// Data structure engineered to support adding more demonstration scenarios in the future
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

const defaultScenarios: DemoScenario[] = [
  {
    id: "dinner-4pax",
    title: "Reserva de Viernes Noche + Consulta de Alérgenos",
    subtitle: "Gestión simultánea de reserva y respuesta precisa sobre carta sin gluten",
    caller: "Marcos Villa (Llamando desde móvil)",
    phone: "+34 654 ••• 912",
    targetTable: "Mesa 5 · Salón Principal (4 comensales · Viernes 21:30h)",
    dialogue: [
      {
        speaker: "CLIENTE",
        time: "00:02",
        text: "¡Buenas tardes! Llamaba para ver si tenéis sitio para cenar este viernes por la noche para un grupo de 4 personas.",
        delayMs: 500,
        triggerEvent: "INICIANDO_CONSULTA",
      },
      {
        speaker: "ALCHI",
        time: "00:07",
        text: "¡Buenas tardes y bienvenidos! Soy Alchi, el asistente de recepción. Claro que sí, estoy consultando nuestro libro digital en este momento... Sí, disponemos de una mesa perfecta en el salón principal a las 21:30h. ¿Te vendría bien esa franja?",
        delayMs: 4000,
        triggerEvent: "MESA_LOCALIZADA",
      },
      {
        speaker: "CLIENTE",
        time: "00:16",
        text: "Sí, a las 21:30 está fenomenal. Por cierto, ¿tenéis opciones sin gluten en la carta? Una persona del grupo es celíaca.",
        delayMs: 9000,
        triggerEvent: "CONSULTA_GASTRONOMICA",
      },
      {
        speaker: "ALCHI",
        time: "00:21",
        text: "¡Por supuesto! Contamos con carta especial sin gluten con protocolo estricto de alérgenos en cocina en todos nuestros platos principales y postres caseros. Para registrar tu mesa para 4 personas a las 21:30h, ¿a qué nombre la dejamos?",
        delayMs: 15000,
        triggerEvent: "PIDIENDO_DATOS",
      },
      {
        speaker: "CLIENTE",
        time: "00:29",
        text: "A nombre de Marcos Villa, por favor.",
        delayMs: 21000,
        triggerEvent: "CONFIRMANDO_RESERVA",
      },
      {
        speaker: "ALCHI",
        time: "00:33",
        text: "¡Estupendo, Marcos! Tu reserva está ya registrada para 4 personas este viernes a las 21:30h. Te acabo de enviar el ticket de confirmación a tu WhatsApp en este instante. ¡Os esperamos con los brazos abiertos!",
        delayMs: 26000,
        triggerEvent: "WHATSAPP_ENVIADO",
      },
    ],
  },
  // Future scenarios can be cleanly injected here without refactoring the UI
];

export default function InteractiveDemo() {
  const [activeScenarioIdx] = useState(0);
  const scenario = defaultScenarios[activeScenarioIdx];

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentLineIndex, setCurrentLineIndex] = useState(-1);
  const [simulatedStatus, setSimulatedStatus] = useState("Listo para escuchar llamada en directo");
  const [whatsappSent, setWhatsappSent] = useState(false);

  useEffect(() => {
    let timers: NodeJS.Timeout[] = [];

    if (isPlaying) {
      setCurrentLineIndex(-1);
      setWhatsappSent(false);
      setSimulatedStatus("Llamada entrante conectada...");

      scenario.dialogue.forEach((line, idx) => {
        const t = setTimeout(() => {
          setCurrentLineIndex(idx);
          if (line.triggerEvent === "MESA_LOCALIZADA") setSimulatedStatus("Disponibilidad verificada · Mesa 5 bloqueada");
          if (line.triggerEvent === "CONSULTA_GASTRONOMICA") setSimulatedStatus("Consultando base de conocimiento RAG de la carta...");
          if (line.triggerEvent === "CONFIRMANDO_RESERVA") setSimulatedStatus("Registrando comensal y protegiendo turno...");
          if (line.triggerEvent === "WHATSAPP_ENVIADO") {
            setSimulatedStatus("Reserva confirmada y notificada con éxito");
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
    setSimulatedStatus("Listo para escuchar llamada en directo");
  };

  return (
    <section id="demostracion" className="py-24 sm:py-32 bg-[#121216] text-stone-100 border-b border-amber-500/10 relative overflow-hidden">
      
      {/* Background illumination */}
      <div className="absolute top-1/2 left-1/4 w-[600px] h-[600px] bg-amber-600/10 rounded-full blur-[150px] pointer-events-none -translate-y-1/2" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-amber-400 bg-amber-500/10 px-3.5 py-1.5 rounded-full border border-amber-500/25 shadow-inner">
            <Volume2 className="w-4 h-4 text-amber-400 animate-pulse" />
            <span>Simulacro Interactivo en Vivo</span>
          </div>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-100 leading-tight">
            Escucha cómo Alchi convierte una llamada en <span className="text-transparent bg-clip-text bg-gradient-to-r from-amber-400 via-amber-200 to-amber-500">una reserva confirmada</span>
          </h2>
          <p className="text-stone-400 text-base sm:text-lg leading-relaxed pt-2">
            Un escenario completo en tiempo real: conversación natural, resolución de dudas gastronómicas, asignación de mesa e integración instantánea con WhatsApp.
          </p>
        </div>

        {/* Interactive Player Console Box */}
        <div className="bg-gradient-to-b from-[#1c1c24] to-[#14141a] rounded-3xl border border-stone-700/80 shadow-2xl p-6 sm:p-10 max-w-5xl mx-auto space-y-8 relative">
          
          {/* Top Control Header */}
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-6 border-b border-stone-800/90 pb-6">
            <div className="space-y-1">
              <span className="text-xs uppercase tracking-wider text-amber-400 font-bold block">
                Escenario 01 · {scenario.subtitle}
              </span>
              <h3 className="font-['Outfit'] text-2xl font-bold text-stone-100 flex items-center gap-2.5">
                <span>{scenario.title}</span>
              </h3>
            </div>

            {/* Action buttons */}
            <div className="flex items-center gap-3 w-full md:w-auto justify-end">
              <button
                onClick={() => setIsPlaying(!isPlaying)}
                className={`flex-1 md:flex-none inline-flex items-center justify-center gap-3 font-bold px-7 py-3.5 rounded-full shadow-lg transition-all duration-200 text-sm ${
                  isPlaying 
                    ? "bg-amber-500/20 text-amber-300 border border-amber-500/50 hover:bg-amber-500/30"
                    : "bg-gradient-to-r from-amber-500 to-amber-600 hover:from-amber-400 hover:to-amber-500 text-stone-950 shadow-amber-900/40 transform hover:scale-105"
                }`}
              >
                {isPlaying ? (
                  <>
                    <Pause className="w-4 h-4 fill-current" />
                    <span>Pausar Simulación</span>
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 fill-current" />
                    <span>Reproducir Llamada Real</span>
                  </>
                )}
              </button>

              <button
                onClick={handleReset}
                title="Reiniciar simulación"
                className="p-3.5 bg-stone-800 hover:bg-stone-700 text-stone-300 rounded-full border border-stone-700 transition-colors"
                aria-label="Reiniciar simulación"
              >
                <RotateCcw className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Center Display: Acoustic Wave & Realtime Transcript */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            
            {/* Left Column: Live Audio Stream & Dialogue (8 cols) */}
            <div className="lg:col-span-7 space-y-5">
              
              {/* Audio Wave Bar */}
              <div className="bg-stone-950/90 rounded-2xl p-5 border border-stone-800 shadow-inner space-y-4">
                <div className="flex items-center justify-between text-xs font-mono">
                  <div className="flex items-center gap-2 text-stone-400">
                    <PhoneCall className="w-3.5 h-3.5 text-amber-400 animate-bounce" />
                    <span>Llamada en Curso: {scenario.caller}</span>
                  </div>
                  <span className={`px-2.5 py-0.5 rounded font-semibold ${isPlaying ? "bg-amber-500/20 text-amber-300" : "bg-stone-800 text-stone-400"}`}>
                    {isPlaying ? "🔴 En Emisión" : "⏸ Esperando Play"}
                  </span>
                </div>

                {/* Animated Bars */}
                <div className="h-16 flex items-center justify-between gap-1 px-2 py-1 bg-[#0c0c0e] rounded-xl border border-stone-900">
                  {[...Array(35)].map((_, i) => (
                    <span
                      key={i}
                      className={`w-1.5 rounded-full transition-all duration-300 ${
                        isPlaying
                          ? `bg-gradient-to-t from-amber-700 via-amber-400 to-amber-200 animate-waveform-${(i % 6) + 1}`
                          : "bg-stone-800 h-3"
                      }`}
                      style={{ height: isPlaying ? `${Math.max(15, Math.sin(i * 0.4) * 70 + 30)}%` : "12px" }}
                    />
                  ))}
                </div>
                
                <p className="text-stone-400 text-xs text-center italic">
                  * Haz clic en &ldquo;Reproducir Llamada&rdquo; para ver la transcripción fluida en tiempo real y la sincronización con la base de datos.
                </p>
              </div>

              {/* Dialogue Transcript Window */}
              <div className="bg-[#16161d] rounded-2xl border border-stone-800 p-5 space-y-4 max-h-[400px] overflow-y-auto custom-scrollbar shadow-sm">
                <h4 className="text-xs uppercase tracking-widest font-bold text-stone-400 pb-2 border-b border-stone-800">
                  Transcripción Acústica en Vivo
                </h4>

                {currentLineIndex === -1 ? (
                  <div className="py-12 text-center text-stone-500 text-sm italic">
                    Pulsa el botón superior para iniciar el flujo conversacional y observar cómo responde Alchi sin locuciones rígidas...
                  </div>
                ) : (
                  <div className="space-y-3.5">
                    {scenario.dialogue.slice(0, currentLineIndex + 1).map((line, idx) => (
                      <div
                        key={idx}
                        className={`p-3.5 rounded-xl border transition-all duration-300 text-sm ${
                          line.speaker === "ALCHI"
                            ? "bg-amber-950/25 border-amber-500/30 text-stone-200 ml-4 shadow-sm"
                            : "bg-stone-900/70 border-stone-800 text-stone-300 mr-4"
                        }`}
                      >
                        <div className="flex items-center justify-between text-[11px] font-mono mb-1">
                          <span className={line.speaker === "ALCHI" ? "text-amber-400 font-bold" : "text-stone-400 font-semibold"}>
                            {line.speaker === "ALCHI" ? "🤖 Alchi (Asistente IA)" : "👤 Comensal"}
                          </span>
                          <span className="text-stone-500">{line.time}</span>
                        </div>
                        <p className="leading-relaxed">{line.text}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Right Column: Live Backend Logic & WhatsApp Token (4 cols) */}
            <div className="lg:col-span-5 space-y-5">
              
              {/* Live Status Card */}
              <div className="bg-stone-950/90 rounded-2xl p-5 border border-stone-800 space-y-4">
                <span className="text-xs uppercase font-bold tracking-widest text-amber-400 block pb-2 border-b border-stone-800">
                  Estado Lógico en Sala
                </span>
                
                <div className="bg-[#1b1b22] p-4 rounded-xl border border-stone-700/60 space-y-2">
                  <span className="text-[11px] font-mono text-stone-400 block">MOTOR DE DISPONIBILIDAD</span>
                  <p className="text-sm font-bold text-stone-200 flex items-center gap-2">
                    <Clock className="w-4 h-4 text-amber-400 shrink-0" />
                    <span>{simulatedStatus}</span>
                  </p>
                </div>

                <div className="bg-[#1b1b22] p-4 rounded-xl border border-stone-700/60 space-y-2">
                  <span className="text-[11px] font-mono text-stone-400 block">MESA SELECCIONADA</span>
                  <p className="text-sm font-bold text-amber-300">
                    {currentLineIndex >= 1 ? scenario.targetTable : "Esperando solicitud..."}
                  </p>
                </div>
              </div>

              {/* WhatsApp Notification Card */}
              <div className={`rounded-2xl border transition-all duration-500 p-5 ${
                whatsappSent 
                  ? "bg-gradient-to-r from-emerald-950/80 to-[#14231b] border-emerald-500/50 shadow-xl shadow-emerald-950/50 scale-105" 
                  : "bg-stone-950/60 border-stone-800/80 opacity-60"
              }`}>
                <div className="flex items-center justify-between pb-3 border-b border-stone-800 mb-4">
                  <div className="flex items-center gap-2">
                    <MessageCircle className={`w-5 h-5 ${whatsappSent ? "text-emerald-400 animate-bounce" : "text-stone-500"}`} />
                    <span className="text-xs uppercase font-bold tracking-wider text-stone-200">
                      Envío WhatsApp Automático
                    </span>
                  </div>
                  {whatsappSent && (
                    <span className="text-[10px] uppercase font-mono bg-emerald-500/20 text-emerald-300 px-2 py-0.5 rounded border border-emerald-500/30 font-bold">
                      ENVIADO AL INSTANTE ✓
                    </span>
                  )}
                </div>

                {whatsappSent ? (
                  <div className="bg-stone-900/90 p-4 rounded-xl border border-emerald-500/30 space-y-2 text-xs text-stone-300 shadow">
                    <div className="font-semibold text-emerald-400 flex items-center justify-between">
                      <span>Alchi Burger & Bar (Oficial)</span>
                      <span className="text-stone-500 text-[10px]">Justo ahora</span>
                    </div>
                    <p className="text-stone-200 text-sm leading-snug">
                      Hola <strong>Marcos</strong>, confirmamos tu reserva para <span className="text-amber-300 font-semibold">4 personas</span> este <span className="text-amber-300 font-semibold">Viernes a las 21:30h</span> en el Salón Principal.
                    </p>
                    <div className="pt-2 border-t border-stone-800 flex items-center justify-between text-[10px] text-stone-400 font-mono">
                      <span>Responder para Confirmar / Cancelar</span>
                      <span className="text-emerald-400">✓✓ Leído</span>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-stone-500 italic text-center py-6">
                    El mensaje de confirmación aparecerá aquí en cuanto Alchi finalice el registro telefónico con el cliente...
                  </p>
                )}
              </div>

            </div>
          </div>

          {/* Footer note on scaling */}
          <div className="pt-4 border-t border-stone-800 text-center text-xs text-stone-500 font-medium">
            * Componente modular preparado en arquitectura de código para integrar múltiples escenarios de demostración personalizados según tu carta y tipología de local.
          </div>

        </div>

      </div>
    </section>
  );
}
