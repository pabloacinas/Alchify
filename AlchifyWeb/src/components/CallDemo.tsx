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

const stageLabels = [
  "Recibe la petición",
  "Comprueba los datos",
  "Pide confirmación",
  "Registra el resultado",
];
export default function CallDemo() {
  const [scenarioId, setScenarioId] = useState("crear");
  const [step, setStep] = useState(-1);
  const [playing, setPlaying] = useState(false);
  const [audioFailed, setAudioFailed] = useState(false);
  const audio = useRef<HTMLAudioElement>(null);
  const scenario = callScenarios.find((s) => s.id === scenarioId)!;
  const current = scenario.steps[Math.max(0, step)];
  const done = step === scenario.steps.length - 1;
  const useAudio = !!scenario.audioSrc && !audioFailed;
  useEffect(() => {
    if (!playing || useAudio) return;
    const timer = window.setTimeout(
      () => {
        if (step >= scenario.steps.length - 1) setPlaying(false);
        else setStep(step + 1);
      },
      step < 0 ? 100 : 3600,
    );
    return () => window.clearTimeout(timer);
  }, [playing, step, scenario, useAudio]);
  useEffect(() => {
    const player = audio.current;
    return () => {
      player?.pause();
    };
  }, []);
  function reset(id = scenarioId) {
    audio.current?.pause();
    if (audio.current) audio.current.currentTime = 0;
    setScenarioId(id);
    setStep(-1);
    setPlaying(false);
    setAudioFailed(false);
  }
  async function toggle() {
    if (playing) {
      setPlaying(false);
      audio.current?.pause();
      return;
    }
    if (done) {
      setStep(-1);
      if (audio.current) audio.current.currentTime = 0;
    }
    setPlaying(true);
    if (useAudio) {
      try {
        await audio.current?.play();
      } catch {
        setAudioFailed(true);
      }
    }
  }
  function next() {
    audio.current?.pause();
    setPlaying(false);
    const nextStep = Math.min(step + 1, scenario.steps.length - 1);
    setStep(nextStep);
    if (useAudio && audio.current)
      audio.current.currentTime =
        scenario.steps[nextStep].atSeconds ?? nextStep * 3.6;
  }
  return (
    <div className="call-demo">
      <div className="call-scenarios" aria-label="Ejemplos de llamada">
        {callScenarios.map((s) => (
          <button
            key={s.id}
            aria-pressed={s.id === scenarioId}
            onClick={() => reset(s.id)}
          >
            {s.name}
          </button>
        ))}
      </div>
      <div className="call-stage">
        <div className="call-conversation">
          <div className="call-topline">
            <span>
              <PhoneCall size={16} /> Alchi Burger
            </span>
            <span className="eyebrow">Ejemplo ilustrativo</span>
          </div>
          <h3>{scenario.title}</h3>
          <div className="call-wave" aria-hidden="true">
            {Array.from({ length: 40 }, (_, i) => (
              <i
                key={i}
                style={{
                  height: `${12 + ((i * 17) % 39)}px`,
                  animationDelay: `${i * 47}ms`,
                }}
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
                ? "Dale al play y sigue la conversación. A la derecha verás qué ocurre con la reserva."
                : current.text}
            </p>
          </div>
          <div className="call-controls">
            <button className="button button-orange" onClick={toggle}>
              {playing ? <Pause size={18} /> : <Play size={18} />}{" "}
              {playing
                ? "Pausar"
                : done
                  ? "Volver a ver"
                  : useAudio
                    ? "Escuchar ejemplo"
                    : "Reproducir ejemplo"}
            </button>
            <button
              className="icon-button"
              onClick={() => reset()}
              aria-label="Reiniciar llamada"
            >
              <RotateCcw size={18} />
            </button>
            <button
              className="icon-button"
              onClick={next}
              disabled={done}
              aria-label="Siguiente paso de la llamada"
            >
              <ChevronRight size={20} />
            </button>
            <span className="call-counter">
              {Math.max(0, step + 1)} / {scenario.steps.length}
            </span>
          </div>
          <div
            className="call-progress"
            role="progressbar"
            aria-label="Progreso de la llamada"
            aria-valuenow={Math.max(0, step + 1)}
            aria-valuemin={0}
            aria-valuemax={scenario.steps.length}
          >
            <span
              style={{
                width: `${((step + 1) / scenario.steps.length) * 100}%`,
              }}
            />
          </div>
          <p className="call-audio-note">
            <Volume2 size={13} />
            {useAudio
              ? "Grabación de ejemplo"
              : "Vista previa sin audio · Puedes avanzar paso a paso"}
          </p>
        </div>
        <div className="call-result">
          <div className="eyebrow">Mientras tanto, en Alchify</div>
          <ol>
            {stageLabels.map((label, index) => (
              <li
                key={label}
                className={step >= 0 && index <= current.stage ? "reached" : ""}
              >
                <span>
                  {step >= 0 && index < current.stage ? (
                    <Check size={13} />
                  ) : (
                    String(index + 1).padStart(2, "0")
                  )}
                </span>
                <div>
                  <strong>{label}</strong>
                  {step >= 0 && index === current.stage && (
                    <p>{current.action}</p>
                  )}
                </div>
              </li>
            ))}
          </ol>
          <div className={`call-receipt ${done ? "complete" : ""}`}>
            <span className="eyebrow">
              {done ? "Resultado del ejemplo" : "En espera"}
            </span>
            <strong>
              {done ? scenario.result : "La reserva aún no ha cambiado"}
            </strong>
            <p>
              {done
                ? scenario.summary
                : "Los cambios se registran después de la confirmación del cliente."}
            </p>
          </div>
        </div>
      </div>
      <details className="demo-transcript">
        <summary>Leer la conversación completa</summary>
        <ol>
          {scenario.steps.map((s, i) => (
            <li key={i}>
              <strong>{s.speaker}</strong>
              <p>{s.text}</p>
            </li>
          ))}
        </ol>
      </details>
      <p className="demo-footnote">
        Simulación del flujo del producto. No es una llamada en directo y no
        modifica los datos de la demo de la aplicación.
      </p>
      {scenario.audioSrc && (
        <audio
          key={scenario.id}
          ref={audio}
          src={scenario.audioSrc}
          preload="none"
          onError={() => setAudioFailed(true)}
          onTimeUpdate={() => {
            const a = audio.current;
            if (a && Number.isFinite(a.duration) && a.duration > 0)
              setStep(
                scenario.steps.reduce(
                  (index, s, i) =>
                    a.currentTime >= (s.atSeconds ?? i * 3.6) ? i : index,
                  -1,
                ),
              );
          }}
          onEnded={() => {
            setPlaying(false);
            setStep(scenario.steps.length - 1);
          }}
        />
      )}
    </div>
  );
}
