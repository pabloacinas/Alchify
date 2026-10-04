"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  CheckCheck,
  ChevronRight,
  MessageCircle,
  RotateCcw,
} from "lucide-react";
const flows = {
  reservar: {
    label: "Consultar y reservar",
    note: "Primero comprueba si hay sitio. El nombre solo se pide cuando el cliente quiere reservar.",
    messages: [
      [
        "cliente",
        "¿Hay sitio el sábado 12 a las 21:00 para cuatro en el comedor?",
      ],
      [
        "alchi",
        "Sí, hay disponibilidad para cuatro a las 21:00 en el comedor.",
      ],
      ["cliente", "Perfecto, quiero reservar."],
      ["alchi", "¿A nombre de quién hago la reserva?"],
      ["cliente", "Ana López."],
      [
        "alchi",
        "Voy a crear una reserva a nombre de Ana López, el sábado 12 a las 21:00, para cuatro en el comedor. ¿Confirmas?",
      ],
      ["cliente", "Sí."],
      [
        "alchi",
        "Tu reserva está confirmada. Código A1203: sábado 12, a las 21:00, cuatro personas en el comedor.",
      ],
    ],
  },
  modificar: {
    label: "Cambiar una reserva",
    note: "Identifica una reserva del propio cliente, comprueba el cambio y pide confirmación.",
    messages: [
      ["cliente", "Quiero cambiar mi reserva A1203 a las 21:30."],
      [
        "alchi",
        "Tu reserva es para el sábado 12 a las 21:00, para cuatro en el comedor. Hay disponibilidad a las 21:30. ¿Confirmas que cambie solo la hora?",
      ],
      ["cliente", "Sí, cambia la hora."],
      [
        "alchi",
        "La reserva A1203 queda para el sábado 12 a las 21:30, para cuatro en el comedor.",
      ],
    ],
  },
  cancelar: {
    label: "Cancelar una reserva",
    note: "Resume la reserva antes de cancelarla. El cambio se aplica tras la confirmación.",
    messages: [
      ["cliente", "Necesito cancelar mi reserva A1203."],
      [
        "alchi",
        "Voy a cancelar la reserva del sábado 12 a las 21:00, para cuatro en el comedor, a nombre de Ana López. ¿Confirmas?",
      ],
      ["cliente", "Sí, cancélala."],
      ["alchi", "Tu reserva A1203 ha quedado cancelada."],
    ],
  },
} as const;
export default function ChatDemo() {
  const [flow, setFlow] = useState<keyof typeof flows>("reservar");
  const [count, setCount] = useState(2);
  const [typing, setTyping] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const scenario = flows[flow];
  useEffect(() => {
    if (!typing) return;
    const t = window.setTimeout(() => {
      setCount((n) => Math.min(n + 2, scenario.messages.length));
      setTyping(false);
    }, 650);
    return () => window.clearTimeout(t);
  }, [typing, scenario]);
  useEffect(() => {
    scroller.current?.scrollTo({
      top: scroller.current.scrollHeight,
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }, [count, typing]);
  return (
    <div className="chat-demo">
      <div className="chat-explanation">
        <div className="eyebrow">Del mensaje a la reserva</div>
        <h3>
          Tan fácil como
          <br />
          seguir hablando.
        </h3>
        <p>
          Con el complemento WhatsApp IA, el cliente escribe como siempre.
          Alchi consulta disponibilidad y le guía en cada gestión.
        </p>
        <div className="chat-flow-options" aria-label="Ejemplos de WhatsApp">
          {Object.entries(flows).map(([key, f]) => (
            <button
              key={key}
              aria-pressed={key === flow}
              onClick={() => {
                setFlow(key as keyof typeof flows);
                setCount(2);
                setTyping(false);
              }}
            >
              {f.label}
              <ArrowUpRight size={18} />
            </button>
          ))}
        </div>
        <p className="chat-flow-note">{scenario.note}</p>
        <span className="demo-footnote">
          Conversación ilustrativa. No envía mensajes ni modifica reservas
          reales.
        </span>
      </div>
      <div className="chat-phone">
        <div className="chat-header">
          <span className="chat-avatar">
            <MessageCircle size={22} />
          </span>
          <div>
            <strong>Alchi Burger</strong>
            <small>Asistente de WhatsApp · Demo</small>
          </div>
          <button
            className="icon-button"
            aria-label="Reiniciar conversación de WhatsApp"
            onClick={() => {
              setCount(2);
              setTyping(false);
            }}
          >
            <RotateCcw size={17} />
          </button>
        </div>
        <div
          className="chat-messages"
          ref={scroller}
          role="log"
          aria-label="Conversación de ejemplo"
        >
          <span className="chat-day">Ejemplo · Sábado 12 de septiembre</span>
          {scenario.messages.slice(0, count).map(([speaker, text], i) => (
            <div
              key={`${flow}-${i}`}
              className={`chat-bubble ${speaker === "cliente" ? "outgoing" : "incoming"}`}
            >
              <span className="sr-only">
                {speaker === "cliente" ? "Cliente" : "Alchi"}:{" "}
              </span>
              <p>{text}</p>
              <span className="chat-timestamp">
                12:{String(30 + i).padStart(2, "0")}
                {speaker === "cliente" && <CheckCheck size={13} />}
              </span>
            </div>
          ))}
          {typing && (
            <div
              className="chat-typing"
              aria-label="Preparando el siguiente mensaje"
            >
              Alchi está escribiendo<span>…</span>
            </div>
          )}
        </div>
        <div className="chat-compose">
          <button
            disabled={typing || count >= scenario.messages.length}
            onClick={() => setTyping(true)}
          >
            {count >= scenario.messages.length
              ? "Conversación completada"
              : typing
                ? "Alchi está escribiendo…"
                : "Continuar conversación"}
            <ChevronRight size={18} />
          </button>
        </div>
      </div>
    </div>
  );
}
