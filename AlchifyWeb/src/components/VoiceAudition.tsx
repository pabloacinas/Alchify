"use client";

import React, { useState, useRef, useEffect } from "react";
import { Play, Pause, Volume2, User, Users, ChevronDown } from "lucide-react";

interface VoiceItem {
  id: string;
  name: string;
  gender: "Masculina" | "Femenina";
  description: string;
  fileUrl: string;
  isDefault?: boolean;
}

const CATALOGO_VOCES: VoiceItem[] = [
  // Voces Masculinas (14)
  { id: "umbriel", name: "Umbriel", gender: "Masculina", description: "Voz Predeterminada · Barítono cálido y acogedor", fileUrl: "/demo/alchi_voz_umbriel.wav", isDefault: true },
  { id: "charon", name: "Charon", gender: "Masculina", description: "Barítono profundo, solemne y sereno", fileUrl: "/demo/alchi_voz_charon.wav" },
  { id: "puck", name: "Puck", gender: "Masculina", description: "Tenor ágil, joven y dinámico", fileUrl: "/demo/alchi_voz_puck.wav" },
  { id: "fenrir", name: "Fenrir", gender: "Masculina", description: "Barítono robusto, tajante y firme", fileUrl: "/demo/alchi_voz_fenrir.wav" },
  { id: "achird", name: "Achird", gender: "Masculina", description: "Registro claro, cordial y versátil", fileUrl: "/demo/alchi_voz_achird.wav" },
  { id: "algenib", name: "Algenib", gender: "Masculina", description: "Tono pausado, sobrio y profesional", fileUrl: "/demo/alchi_voz_algenib.wav" },
  { id: "algieba", name: "Algieba", gender: "Masculina", description: "Timbre fresco, moderno y hospitalario", fileUrl: "/demo/alchi_voz_algieba.wav" },
  { id: "alnilam", name: "Alnilam", gender: "Masculina", description: "Vocalización nítida y de gran claridad", fileUrl: "/demo/alchi_voz_alnilam.wav" },
  { id: "orus", name: "Orus", gender: "Masculina", description: "Tenor amable y cercano para sala", fileUrl: "/demo/alchi_voz_orus.wav" },
  { id: "rasalgethi", name: "Rasalgethi", gender: "Masculina", description: "Barítono elegante, suave y reposado", fileUrl: "/demo/alchi_voz_rasalgethi.wav" },
  { id: "sadachbia", name: "Sadachbia", gender: "Masculina", description: "Proyección enérgica, rápida y resolutiva", fileUrl: "/demo/alchi_voz_sadachbia.wav" },
  { id: "sadaltager", name: "Sadaltager", gender: "Masculina", description: "Timbre equilibrado y de alta rotación", fileUrl: "/demo/alchi_voz_sadaltager.wav" },
  { id: "schedar", name: "Schedar", gender: "Masculina", description: "Voz institucional firme y distinguida", fileUrl: "/demo/alchi_voz_schedar.wav" },
  { id: "zubenelgenubi", name: "Zubenelgenubi", gender: "Masculina", description: "Registro envolvente, cálido y tradicional", fileUrl: "/demo/alchi_voz_zubenelgenubi.wav" },

  // Voces Femeninas (13)
  { id: "aoede", name: "Aoede", gender: "Femenina", description: "Soprano cálida, expresiva y muy natural", fileUrl: "/demo/alchi_voz_aoede.wav" },
  { id: "kore", name: "Kore", gender: "Femenina", description: "Timbre sereno, amable y cercano", fileUrl: "/demo/alchi_voz_kore.wav" },
  { id: "leda", name: "Leda", gender: "Femenina", description: "Voz elegante, reposada y distinguida", fileUrl: "/demo/alchi_voz_leda.wav" },
  { id: "achernar", name: "Achernar", gender: "Femenina", description: "Registro nítido con excelente inteligibilidad", fileUrl: "/demo/alchi_voz_achernar.wav" },
  { id: "callirrhoe", name: "Callirrhoe", gender: "Femenina", description: "Tono fresco, ágil y de ritmo dinámico", fileUrl: "/demo/alchi_voz_callirrhoe.wav" },
  { id: "despina", name: "Despina", gender: "Femenina", description: "Proyección suave, amable y hospitalaria", fileUrl: "/demo/alchi_voz_despina.wav" },
  { id: "erinome", name: "Erinome", gender: "Femenina", description: "Vocalización clara, ejecutiva y profesional", fileUrl: "/demo/alchi_voz_erinome.wav" },
  { id: "gacrux", name: "Gacrux", gender: "Femenina", description: "Timbre equilibrado para entornos casual", fileUrl: "/demo/alchi_voz_gacrux.wav" },
  { id: "laomedeia", name: "Laomedeia", gender: "Femenina", description: "Voz melodiosa, armoniosa y acogedora", fileUrl: "/demo/alchi_voz_laomedeia.wav" },
  { id: "pulcherrima", name: "Pulcherrima", gender: "Femenina", description: "Registro brillante y de moderna presencia", fileUrl: "/demo/alchi_voz_pulcherrima.wav" },
  { id: "sulafat", name: "Sulafat", gender: "Femenina", description: "Tono resolutivo y altamente fiable", fileUrl: "/demo/alchi_voz_sulafat.wav" },
  { id: "vindemiatrix", name: "Vindemiatrix", gender: "Femenina", description: "Proyección sobria, formal y de etiqueta", fileUrl: "/demo/alchi_voz_vindemiatrix.wav" },
  { id: "zephyr", name: "Zephyr", gender: "Femenina", description: "Voz joven, fluida y con gran ligereza", fileUrl: "/demo/alchi_voz_zephyr.wav" },
];

export default function VoiceAudition() {
  const [activeTab, setActiveTab] = useState<"Masculina" | "Femenina">("Masculina");
  const [selectedVoice, setSelectedVoice] = useState<VoiceItem>(CATALOGO_VOCES[0]);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const vocesFiltradas = CATALOGO_VOCES.filter(v => v.gender === activeTab);

  const createAudio = (voice: VoiceItem) => {
    audioRef.current?.pause();
    const player = new Audio(voice.fileUrl);
    player.preload = "auto";
    player.dataset.voiceId = voice.id;
    player.onplay = () => setIsPlaying(true);
    player.onpause = () => setIsPlaying(false);
    player.onended = () => setIsPlaying(false);
    player.onerror = () => setIsPlaying(false);
    audioRef.current = player;
    return player;
  };

  useEffect(() => () => audioRef.current?.pause(), []);

  const togglePlay = () => {
    const player =
      audioRef.current?.dataset.voiceId === selectedVoice.id
        ? audioRef.current
        : createAudio(selectedVoice);
    if (isPlaying) {
      player.pause();
    } else {
      player.load();
      player.play().catch(err => {
        console.error("Error reproduciendo:", err);
        setIsPlaying(false);
      });
    }
  };

  const handleSelectVoiceById = (id: string) => {
    const found = CATALOGO_VOCES.find(v => v.id === id);
    if (!found) return;
    if (found.id === selectedVoice.id) {
      togglePlay();
      return;
    }
    setIsPlaying(false);
    setSelectedVoice(found);
    createAudio(found).play().catch(err => {
      console.error("Error reproduciendo:", err);
      setIsPlaying(false);
    });
  };

  const handleTabChange = (gender: "Masculina" | "Femenina") => {
    setActiveTab(gender);
    const firstVoice = CATALOGO_VOCES.find((voice) => voice.gender === gender);
    if (firstVoice && firstVoice.id !== selectedVoice.id) {
      audioRef.current?.pause();
      audioRef.current = null;
      setIsPlaying(false);
      setSelectedVoice(firstVoice);
    }
  };

  return (
    <section id="voces" className="py-20 sm:py-28 bg-[#121216] text-stone-100 border-t border-b border-stone-800 relative">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Encabezado limpio y directo (sin kickers ni elementos superfluos) */}
        <div className="text-center space-y-3 mb-12">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-white">
            El tono exacto para la <span className="text-amber-500">identidad de tu sala</span>
          </h2>
          <p className="text-stone-300 text-base sm:text-lg max-w-2xl mx-auto font-normal">
            Escucha el saludo de Alchi Burger en los diferentes timbres nativos de <strong className="text-stone-100 font-semibold">Google Cloud & Gemini Live</strong>.
          </p>
        </div>

        {/* Consola Acústica Minimalista e Intuitiva */}
        <div className="bg-[#0c0c0e] border border-stone-800/90 rounded-3xl p-6 sm:p-10 shadow-2xl relative overflow-hidden">
          <div className="absolute top-0 left-1/2 -translate-x-1/2 w-96 h-40 bg-amber-600/10 rounded-full blur-3xl pointer-events-none" />

          {/* Paso 1: Pestañas de Género Acústico */}
          <div className="flex justify-center mb-8">
            <div className="inline-flex p-1.5 bg-stone-900/90 border border-stone-800 rounded-2xl w-full sm:w-auto">
              <button
                type="button"
                onClick={() => handleTabChange("Masculina")}
                className={`flex-1 sm:flex-initial px-6 py-2.5 rounded-xl text-sm font-bold transition-all flex items-center justify-center gap-2 ${
                  activeTab === "Masculina"
                    ? "bg-amber-500 text-amber-950 shadow-md"
                    : "text-stone-300 hover:text-white"
                }`}
              >
                <User className="w-4 h-4" />
                <span>Voces Masculinas (14)</span>
              </button>
              <button
                type="button"
                onClick={() => handleTabChange("Femenina")}
                className={`flex-1 sm:flex-initial px-6 py-2.5 rounded-xl text-sm font-bold transition-all flex items-center justify-center gap-2 ${
                  activeTab === "Femenina"
                    ? "bg-amber-500 text-amber-950 shadow-md"
                    : "text-stone-300 hover:text-white"
                }`}
              >
                <Users className="w-4 h-4" />
                <span>Voces Femeninas (13)</span>
              </button>
            </div>
          </div>

          {/* Paso 2: Selector Desplegable Intuitivo */}
          <div className="space-y-2 mb-8 max-w-lg mx-auto">
            <label htmlFor="selector-voz" className="block text-xs uppercase font-bold tracking-wider text-stone-400 text-center">
              Selecciona una voz para probar al instante
            </label>
            <div className="relative">
              <select
                id="selector-voz"
                value={selectedVoice.id}
                onChange={(e) => handleSelectVoiceById(e.target.value)}
                aria-label="Selector de voz para audición"
                className="w-full appearance-none bg-stone-900/80 border-2 border-stone-700 hover:border-amber-500/80 text-white font-semibold rounded-2xl px-5 py-4 pr-12 text-base focus:outline-none focus:border-amber-400 transition-colors shadow-inner cursor-pointer"
              >
                {vocesFiltradas.map((voz) => (
                  <option key={voz.id} value={voz.id} className="bg-stone-950 text-stone-200 py-2">
                    {voz.name} &mdash; {voz.description}
                  </option>
                ))}
              </select>
              <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-4 text-amber-400">
                <ChevronDown className="w-5 h-5" />
              </div>
            </div>
          </div>

          {/* Paso 3: Tarjeta del Saludo en Vivo */}
          <div className="bg-[#14120e]/90 border border-amber-500/30 rounded-2xl p-6 sm:p-8 mb-8 text-center space-y-4 relative">
            <div className="flex items-center justify-center gap-2">
              <span className="text-sm font-bold text-amber-400">
                {selectedVoice.name}
              </span>
              <span className="text-stone-600">&bull;</span>
              <span className="text-xs text-stone-300">
                {selectedVoice.description}
              </span>
              {selectedVoice.isDefault && (
                <span className="ml-2 bg-amber-500/20 text-amber-300 text-[11px] font-bold px-2 py-0.5 rounded-full border border-amber-500/30">
                  Voz Alchi Burger
                </span>
              )}
            </div>

            <p className="font-serif text-lg sm:text-2xl text-white italic tracking-wide leading-relaxed max-w-xl mx-auto">
              ¡Buenos días! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?
            </p>

            {/* Simulación Visual de Ondas Acústicas */}
            <div className="flex items-center justify-center gap-1.5 h-6 pt-2">
              <Volume2 className={`w-4 h-4 mr-2 transition-colors duration-300 ${isPlaying ? "text-amber-400 animate-pulse" : "text-stone-500"}`} />
              {[
                20, 35, 55, 85, 95, 65, 40, 90, 70, 45, 30, 80, 60, 35
              ].map((val, i) => (
                <span
                  key={i}
                  className={`w-1 rounded-full transition-all duration-300 ${
                    isPlaying ? "bg-amber-400 animate-[pulse_0.5s_ease-in-out_infinite_alternate]" : "bg-stone-800 h-1.5"
                  }`}
                  style={{
                    height: isPlaying ? `${Math.max(6, val % 22 + 4)}px` : "6px",
                    animationDelay: `${(i * 0.07) % 0.7}s`
                  }}
                />
              ))}
              <span className="ml-2 text-xs font-mono text-stone-400">
                {isPlaying ? "Pronunciando..." : "Listo para reproducir"}
              </span>
            </div>
          </div>

          {/* Paso 4: Botón Maestro de Acción */}
          <div className="flex justify-center">
            <button
              onClick={togglePlay}
              type="button"
              className={`w-full sm:w-80 px-8 py-4 rounded-2xl font-bold text-base transition-all duration-300 flex items-center justify-center gap-3 shadow-xl ${
                isPlaying
                  ? "bg-amber-500 text-amber-950 hover:bg-amber-400 ring-2 ring-amber-400 ring-offset-2 ring-offset-[#0c0c0e]"
                  : "bg-stone-100 text-stone-950 hover:bg-white hover:scale-[1.02]"
              }`}
            >
              {isPlaying ? (
                <>
                  <Pause className="w-5 h-5 fill-amber-950 shrink-0" />
                  <span>Pausar muestra</span>
                </>
              ) : (
                <>
                  <Play className="w-5 h-5 fill-stone-950 shrink-0 ml-0.5" />
                  <span>Escuchar voz {selectedVoice.name}</span>
                </>
              )}
            </button>
          </div>

        </div>

      </div>
    </section>
  );
}
