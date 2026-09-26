"use client";

import { useState } from "react";
import {
  ArrowRight,
  CalendarCheck,
  Check,
  MessageCircle,
  PhoneCall,
  SearchCheck,
  Table2,
} from "lucide-react";

const steps = [
  {
    title: "El cliente llama o escribe",
    detail: "Contacta por teléfono o WhatsApp como hace normalmente.",
  },
  {
    title: "Alchify entiende qué necesita",
    detail: "Una reserva, un cambio, una cancelación o una consulta habitual.",
  },
  {
    title: "Consulta el restaurante",
    detail: "Comprueba disponibilidad, horarios, zonas, mesas y reglas del negocio.",
  },
  {
    title: "Lo deja gestionado",
    detail: "Actualiza la reserva y la disponibilidad, y envía la confirmación correspondiente.",
  },
] as const;

export default function ProductJourney() {
  const [active, setActive] = useState(0);
  const [instant, setInstant] = useState(false);

  return (
    <div className="product-journey" data-instant={instant || undefined}>
      <div className="product-journey-steps" aria-label="Pasos de una gestión de reserva">
        {steps.map((step, index) => (
          <button
            key={step.title}
            type="button"
            aria-pressed={active === index}
            onClick={(event) => {
              setInstant(event.detail === 0);
              setActive(index);
            }}
          >
            <span className="product-journey-number">0{index + 1}</span>
            <span className="product-journey-step-copy">
              <strong>{step.title}</strong>
              <small>{step.detail}</small>
            </span>
            <ArrowRight size={20} aria-hidden="true" />
          </button>
        ))}
      </div>

      <div className="product-journey-canvas" aria-hidden="true">
        <div className="product-journey-canvas-head">
          <span>Alchify / Recorrido de una reserva</span>
          <span>Ejemplo visual</span>
        </div>
        <div className="product-journey-stage">
          <div className="product-journey-scene" data-active={active === 0}>
            <div className="product-journey-scene-label"><PhoneCall size={17} /> 01 / Entrada</div>
            <div className="product-journey-message">
              <MessageCircle size={25} strokeWidth={1.5} />
              <p>“¿Tenéis mesa para seis hoy a las diez?”</p>
            </div>
            <div className="product-journey-scene-foot"><span>Teléfono</span><span>WhatsApp</span></div>
          </div>

          <div className="product-journey-scene" data-active={active === 1}>
            <div className="product-journey-scene-label"><SearchCheck size={17} /> 02 / Comprensión</div>
            <strong className="product-journey-scene-title">Una petición, datos claros.</strong>
            <div className="product-journey-facts">
              <span>Intención <strong>Reserva nueva</strong></span>
              <span>Personas <strong>6</strong></span>
              <span>Hora <strong>22:00</strong></span>
            </div>
          </div>

          <div className="product-journey-scene" data-active={active === 2}>
            <div className="product-journey-scene-label"><Table2 size={17} /> 03 / Disponibilidad</div>
            <strong className="product-journey-scene-title">La sala responde.</strong>
            <div className="product-journey-tables">
              <span>M10</span><span>M11</span><span className="is-selected">M12</span><span className="is-selected">M13</span>
            </div>
            <p className="product-journey-table-note">22:00 · 6 personas · Interior</p>
          </div>

          <div className="product-journey-scene" data-active={active === 3}>
            <div className="product-journey-scene-label"><CalendarCheck size={17} /> 04 / Resultado</div>
            <div className="product-journey-confirmation"><Check size={30} strokeWidth={2} /><strong>Reserva confirmada.</strong></div>
            <div className="product-journey-confirmation-foot"><span><Table2 size={16} /> Mesa asignada</span><span><MessageCircle size={16} /> Cliente informado</span></div>
          </div>
        </div>
        <div className="product-journey-canvas-foot"><span>El mismo motor para cada canal</span><span>0{active + 1} / 04</span></div>
      </div>
    </div>
  );
}
