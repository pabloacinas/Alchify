"use client";

import type { CSSProperties } from "react";
import { useState } from "react";
import { ArrowUpRight, CalendarX2 } from "lucide-react";

const money = (value: number) =>
  new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(value);

export default function RoiCalculator() {
  const [dailyCalls, setDailyCalls] = useState(20);
  const [missed, setMissed] = useState(20);
  const [reservationRate, setReservationRate] = useState(50);
  const [people, setPeople] = useState(3);
  const [ticket, setTicket] = useState(30);

  const missedCalls = dailyCalls * 30 * (missed / 100);
  const reservationOpportunities = missedCalls * (reservationRate / 100);
  const opportunity = reservationOpportunities * people * ticket;
  const fields = [
    { label: "Llamadas recibidas al día", value: dailyCalls, set: setDailyCalls, min: 1, max: 100, step: 1, suffix: "" },
    { label: "Porcentaje que no consigues atender", value: missed, set: setMissed, min: 0, max: 60, step: 1, suffix: "%" },
    { label: "Porcentaje de llamadas que terminan en una reserva nueva", value: reservationRate, set: setReservationRate, min: 0, max: 100, step: 1, suffix: "%" },
    { label: "Personas por reserva", value: people, set: setPeople, min: 1, max: 12, step: 1, suffix: "" },
    { label: "Ticket medio por persona", value: ticket, set: setTicket, min: 10, max: 120, step: 5, suffix: " €" },
  ];

  return (
    <section id="calculadora-roi" className="roi-section">
      <div className="site-container">
        <span className="alchify-rule-label">Calculadora de oportunidades</span>
        <div className="section-heading">
          <h2>¿Cuánto pueden costarte las llamadas que no atiendes?</h2>
          <p>
            Basta con perder unas pocas reservas cada semana para que el impacto
            empiece a notarse. Ajusta los datos a la realidad de tu restaurante.
          </p>
        </div>

        <div className="roi-layout">
          <div className="roi-inputs">
            {fields.map((field) => (
              <label key={field.label} className="roi-field">
                <span>
                  {field.label}
                  <strong>{field.value.toLocaleString("es-ES")}{field.suffix}</strong>
                </span>
                <input
                  type="range"
                  aria-label={field.label}
                  aria-valuetext={String(field.value) + field.suffix}
                  min={field.min}
                  max={field.max}
                  step={field.step}
                  value={field.value}
                  onChange={(event) => field.set(Number(event.target.value))}
                  style={{
                    "--range-progress": `${((field.value - field.min) / (field.max - field.min)) * 100}%`,
                  } as CSSProperties}
                />
                <small>
                  <span>{field.min}{field.suffix}</span>
                  <span>{field.max}{field.suffix}</span>
                </small>
              </label>
            ))}
          </div>

          <div className="roi-result" aria-live="polite">
            <CalendarX2 size={28} aria-hidden="true" />
            <span className="eyebrow">Ingresos potencialmente en juego</span>
            <div className="roi-amount" key={Math.round(opportunity)}>
              {money(opportunity)}<small>/ mes</small>
            </div>
            <div className="roi-result-summary">
              <span><strong>{Math.round(missedCalls)}</strong> llamadas no atendidas / mes</span>
              <span><strong>{money(opportunity / 30)}</strong> potenciales / día</span>
            </div>
            <p>
              Hasta <strong>{Math.round(reservationOpportunities)} oportunidades de reserva</strong>{" "}
              pueden quedar sin atender al mes con los valores que has indicado.
            </p>
            <a href="#contacto" className="button button-orange">
              Quiero dejar de perder reservas <ArrowUpRight size={17} />
            </a>
          </div>
        </div>

        <p className="roi-disclaimer">
          Estimación orientativa: llamadas diarias × 30 días × porcentaje no
          atendido × porcentaje que termina en una reserva nueva × personas ×
          ticket medio. El 50 % inicial es un supuesto ajustable, no un dato
          medido. El resultado no representa ingresos garantizados.
        </p>
      </div>
    </section>
  );
}
