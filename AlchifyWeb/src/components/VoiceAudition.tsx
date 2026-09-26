"use client";

import React, { useState, useRef, useEffect } from "react";
import { Play, Pause, Volume2, ChevronDown } from "lucide-react";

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
  const [isPlaying, setIsPlaying] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const vocesFiltradas = CATALOGO_VOCES.filter((voice) => voice.gender === activeTab);

  const createAudio = (voice: VoiceItem) => {
    audioRef.current?.pause();
    const player = new Audio(voice.fileUrl);
    player.preload = "none";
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
      player.play().catch(() => setIsPlaying(false));
    }
  };

  const handleSelectVoiceById = (id: string) => {
    const voice = CATALOGO_VOCES.find((item) => item.id === id);
    if (!voice) return;
    if (voice.id === selectedVoice.id) {
      togglePlay();
      return;
    }
    setIsPlaying(false);
    setSelectedVoice(voice);
    createAudio(voice).play().catch(() => setIsPlaying(false));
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
    <section id="voces" className="voice-section">
      <div className="site-container">
        <span className="alchify-rule-label">Voces</span>
        <div className="section-heading">
          <h2>Una voz para <em>cada sala.</em></h2>
          <p>Escucha el saludo de Alchi Burger en las 27 voces disponibles para el asistente.</p>
        </div>

        <div className="voice-console">
          <div className="voice-tabs" role="group" aria-label="Filtrar voces">
            {(["Masculina", "Femenina"] as const).map((gender) => (
              <button
                key={gender}
                type="button"
                aria-pressed={activeTab === gender}
                onClick={() => handleTabChange(gender)}
              >
                Voces {gender === "Masculina" ? "masculinas (14)" : "femeninas (13)"}
              </button>
            ))}
          </div>

          <div className="voice-controls">
            <label htmlFor="selector-voz">Selecciona una voz</label>
            <div className="voice-select">
              <select
                id="selector-voz"
                value={selectedVoice.id}
                onChange={(event) => handleSelectVoiceById(event.target.value)}
              >
                {vocesFiltradas.map((voice) => (
                  <option key={voice.id} value={voice.id}>
                    {voice.name} — {voice.description}
                  </option>
                ))}
              </select>
              <ChevronDown size={18} aria-hidden="true" />
            </div>
          </div>

          <div className="voice-sample">
            <div className="voice-sample-heading">
              <span>{selectedVoice.name}</span>
              {selectedVoice.isDefault && <small>Voz Alchi Burger</small>}
            </div>
            <p className="voice-description">{selectedVoice.description}</p>
            <blockquote>
              ¡Buenos días! Gracias por llamar a Alchi Burger. Soy el asistente virtual. ¿En qué puedo ayudarte?
            </blockquote>
            <p className="voice-status" aria-live="polite">
              <Volume2 size={18} aria-hidden="true" />
              {isPlaying ? "Reproduciendo muestra" : "Muestra lista para escuchar"}
            </p>
          </div>

          <button className="voice-play" onClick={togglePlay} type="button">
            {isPlaying ? <Pause size={18} aria-hidden="true" /> : <Play size={18} aria-hidden="true" />}
            {isPlaying ? "Pausar muestra" : `Escuchar voz ${selectedVoice.name}`}
          </button>
        </div>
      </div>
    </section>
  );
}
