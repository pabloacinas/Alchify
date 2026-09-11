"use client";

import { useEffect, useRef, useState } from "react";
import {
  Check,
  ChevronRight,
  Pause,
  PhoneCall,
  Play,
  RotateCcw,
  Volume2,
} from "lucide-react";
import { callScenarios } from "@/lib/call-scenarios";

const voices = [
  "Umbriel", "Charon", "Puck", "Fenrir", "Achird", "Algenib", "Algieba",
  "Alnilam", "Orus", "Rasalgethi", "Sadachbia", "Sadaltager", "Schedar",
  "Zubenelgenubi", "Achernar", "Aoede", "Callirrhoe", "Despina", "Erinome",
  "Gacrux", "Kore", "Laomedeia", "Leda", "Pulcherrima", "Sulafat",
  "Vindemiatrix", "Zephyr",
] as const;

const stageLabels = [
  "Recibe la petición",
  "Comprueba los datos",
  "Pide confirmación",
  "Registra el resultado",
];

export default function CallDemo() {
  const [scenarioId, setScenarioId] = useState("crear");
  const [voice, setVoice] = useState<(typeof voices)[number]>("Umbriel");
  const [step, setStep] = useState(-1);
  const [playing, setPlaying] = useState(false);
  const [audioFailed, setAudioFailed] = useState(false);
  const audio = useRef<HTMLAudioElement>(null);
  const scenario = callScenarios.find((item) => item.id === scenarioId)!;
  const current = scenario.steps[Math.max(0, step)];
  const done = step === scenario.steps.length - 1 && !playing;

  function sourceFor(index: number, selectedVoice = voice) {
    const line = scenario.steps[index];
    const filename =
      line.speaker === "Alchi"
        ? `${selectedVoice.toLowerCase()}_${line.audioNumber}.wav`
        : `cliente_${line.audioNumber}.wav`;
    return `/demo/${scenario.audioDirectory}/${filename}`;
  }

  async function playStep(index: number) {
    const player = audio.current;
    if (!player) return;
    const source = sourceFor(index);
    if (player.getAttribute("src") !== source) {
      player.src = source;
      player.load();
    }
    setStep(index);
    setPlaying(true);
    setAudioFailed(false);
    try {
      await player.play();
    } catch {
      setAudioFailed(true);
      setPlaying(false);
    }
  }

  function reset(id = scenarioId) {
    audio.current?.pause();
    if (audio.current) {
      audio.current.removeAttribute("src");
      audio.current.load();
    }
    setScenarioId(id);
    setStep(-1);
    setPlaying(false);
    setAudioFailed(false);
  }

  async function toggle() {
    if (playing) {
      audio.current?.pause();
      setPlaying(false);
      return;
    }
    if (step < 0 || done) {
      await playStep(0);
      return;
    }
    try {
      setPlaying(true);
      await audio.current?.play();
    } catch {
      setAudioFailed(true);
      setPlaying(false);
    }
  }

  function next() {
    audio.current?.pause();
    const nextStep = Math.min(step + 1, scenario.steps.length - 1);
    const player = audio.current;
    if (player) {
      player.src = sourceFor(nextStep);
      player.load();
    }
    setStep(nextStep);
    setPlaying(false);
  }

  useEffect(() => () => audio.current?.pause(), []);

  return (
    <div className="call-demo">
      <div className="call-scenarios" aria-label="Ejemplos de llamada">
        {callScenarios.map((item) => (
          <button
            key={item.id}
            aria-pressed={item.id === scenarioId}
            onClick={() => reset(item.id)}
          >
            {item.name}
          </button>
        ))}
      </div>

      <div className="call-voice-picker">
        <label htmlFor={`call-demo-voice-${scenarioId}`}>Voz de Alchi</label>
        <select
          id={`call-demo-voice-${scenarioId}`}
          value={voice}
          onChange={(event) => {
            setVoice(event.target.value as (typeof voices)[number]);
            reset();
          }}
        >
          {voices.map((item) => (
            <option key={item} value={item}>{item}</option>
          ))}
        </select>
        <span>La conversación completa se reproduce con la voz elegida.</span>
      </div>

      <div className="call-stage">
        <div className="call-conversation">
          <div className="call-topline">
            <span><PhoneCall size={16} /> Alchi Burger · Voz {voice}</span>
            <span className="eyebrow">Llamada de ejemplo</span>
          </div>
          <h3>{scenario.title}</h3>
          <div className="call-wave" aria-hidden="true">
            {Array.from({ length: 40 }, (_, index) => (
              <i
                key={index}
                style={{ height: `${12 + ((index * 17) % 39)}px`, animationDelay: `${index * 47}ms` }}
                className={playing ? "playing" : ""}
              />
            ))}
          </div>
          <div className="call-caption" aria-live="polite" aria-atomic="true">
            <span className="call-speaker">
              {step < 0 ? "Una conversación natural" : current.speaker}
            </span>
            <p>
              {step < 0
                ? "Elige una voz, pulsa reproducir y escucha la llamada completa."
                : current.text}
            </p>
          </div>
          <div className="call-controls">
            <button className="button button-orange" onClick={toggle}>
              {playing ? <Pause size={18} /> : <Play size={18} />} {playing ? "Pausar" : done ? "Volver a escuchar" : step >= 0 ? "Continuar" : "Escuchar llamada"}
            </button>
            <button className="icon-button" onClick={() => reset()} aria-label="Reiniciar llamada">
              <RotateCcw size={18} />
            </button>
            <button className="icon-button" onClick={next} disabled={done} aria-label="Siguiente intervención">
              <ChevronRight size={20} />
            </button>
            <span className="call-counter">{Math.max(0, step + 1)} / {scenario.steps.length}</span>
          </div>
          <div className="call-progress" role="progressbar" aria-label="Progreso de la llamada" aria-valuenow={Math.max(0, step + 1)} aria-valuemin={0} aria-valuemax={scenario.steps.length}>
            <span style={{ width: `${((step + 1) / scenario.steps.length) * 100}%` }} />
          </div>
          <p className={`call-audio-note${audioFailed ? " error" : ""}`}>
            <Volume2 size={13} />
            {audioFailed ? "No se ha podido reproducir este audio" : "Audio real de Alchi Burger · Cliente y asistente"}
          </p>
        </div>

        <div className="call-result">
          <div className="eyebrow">Mientras tanto, en Alchify</div>
          <ol>
            {stageLabels.map((label, index) => (
              <li key={label} className={step >= 0 && index <= current.stage ? "reached" : ""}>
                <span>{step >= 0 && index < current.stage ? <Check size={13} /> : String(index + 1).padStart(2, "0")}</span>
                <div>
                  <strong>{label}</strong>
                  {step >= 0 && index === current.stage && <p>{current.action}</p>}
                </div>
              </li>
            ))}
          </ol>
          <div className={`call-receipt ${done ? "complete" : ""}`}>
            <span className="eyebrow">{done ? "Resultado del ejemplo" : "En espera"}</span>
            <strong>{done ? scenario.result : "La gestión aún no ha terminado"}</strong>
            <p>{done ? scenario.summary : "Los cambios se registran después de la confirmación del cliente."}</p>
          </div>
        </div>
      </div>

      <details className="demo-transcript">
        <summary>Leer la conversación completa</summary>
        <ol>
          {scenario.steps.map((item, index) => (
            <li key={index}><strong>{item.speaker}</strong><p>{item.text}</p></li>
          ))}
        </ol>
      </details>
      <p className="demo-footnote">
        Simulación del flujo del producto. No modifica los datos de la demo de la aplicación.
      </p>
      <audio
        ref={audio}
        preload="auto"
        onEnded={() => {
          const nextStep = step + 1;
          if (nextStep < scenario.steps.length) void playStep(nextStep);
          else setPlaying(false);
        }}
        onError={() => {
          setAudioFailed(true);
          setPlaying(false);
        }}
      />
    </div>
  );
}
