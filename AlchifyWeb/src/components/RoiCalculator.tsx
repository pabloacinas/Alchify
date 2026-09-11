"use client";
import { useState } from "react";
import { ArrowUpRight } from "lucide-react";
const money = (n: number) =>
  new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(n);
export default function RoiCalculator() {
  const [calls, setCalls] = useState(500);
  const [missed, setMissed] = useState(20);
  const [booking, setBooking] = useState(50);
  const [ticket, setTicket] = useState(75);
  const missedBookings = calls * (missed / 100) * (booking / 100);
  const fields = [
    {
      label: "Llamadas al mes",
      value: calls,
      set: setCalls,
      min: 100,
      max: 3000,
      step: 50,
      suffix: "",
    },
    {
      label: "Llamadas sin atender",
      value: missed,
      set: setMissed,
      min: 0,
      max: 60,
      step: 1,
      suffix: "%",
    },
    {
      label: "Llamadas que buscan reservar",
      value: booking,
      set: setBooking,
      min: 0,
      max: 100,
      step: 5,
      suffix: "%",
    },
    {
      label: "Cuenta media por reserva",
      value: ticket,
      set: setTicket,
      min: 10,
      max: 300,
      step: 5,
      suffix: " €",
    },
  ];
  return (
    <section id="calculadora-roi" className="roi-section">
      <div className="site-container">
        <span className="alchify-rule-label">Ponle números a tu servicio</span>
        <div className="section-heading">
          <h2>
            ¿Qué pasa cuando
            <br />
            nadie lo coge?
          </h2>
          <p>
            Explora un escenario con tus propios datos. Esta calculadora es una
            estimación, no una promesa de ingresos.
          </p>
        </div>
        <div className="roi-layout">
          <div className="roi-inputs">
            {fields.map((f) => (
              <label key={f.label} className="roi-field">
                <span>
                  {f.label}
                  <strong>
                    {f.value.toLocaleString("es-ES")}
                    {f.suffix}
                  </strong>
                </span>
                <input
                  type="range"
                  aria-label={f.label}
                  aria-valuetext={`${f.value}${f.suffix}`}
                  min={f.min}
                  max={f.max}
                  step={f.step}
                  value={f.value}
                  onChange={(e) => f.set(Number(e.target.value))}
                />
                <small>
                  {f.min}
                  {f.suffix}
                  <span>
                    {f.max.toLocaleString("es-ES")}
                    {f.suffix}
                  </span>
                </small>
              </label>
            ))}
          </div>
          <div className="roi-result">
            <span className="eyebrow">Facturación potencial asociada</span>
            <div className="roi-amount">
              {money(missedBookings * ticket)}
              <small>/ mes</small>
            </div>
            <p>
              Equivalente a unas{" "}
              <strong>{Math.round(missedBookings)} posibles reservas</strong> en
              las llamadas no atendidas, con los valores que has indicado.
            </p>
            <div className="roi-hours">
              <strong>{Math.round((calls * 2) / 60)} h</strong>
              <span>
                de conversación telefónica al mes
                <br />
                si cada llamada dura 2 minutos
              </span>
            </div>
            <a href="#contacto" className="button button-orange">
              Valorar mi caso <ArrowUpRight size={17} />
            </a>
          </div>
        </div>
        <p className="roi-disclaimer">
          Cálculo: llamadas × porcentaje sin atender × intención de reserva ×
          cuenta media. Supone una reserva por llamada con intención de
          reservar. No descuenta clientes que contactan de nuevo ni tiene en
          cuenta aforo, cancelaciones, costes o margen. El resultado no
          representa pérdidas ni ahorro garantizados.
        </p>
      </div>
    </section>
  );
}
