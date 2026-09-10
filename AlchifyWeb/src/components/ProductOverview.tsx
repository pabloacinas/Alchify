"use client";
import { useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  Check,
  MessageCircle,
  PhoneCall,
} from "lucide-react";

const complete = [
  ["Comprueba el hueco", "Fecha, hora, personas y zona."],
  ["Encuentra las mesas", "Una mesa o una combinación para el grupo."],
  ["Confirma la reserva", "Valida y registra los datos de la gestión."],
  ["Prepara el resguardo", "Por el canal configurado para el cliente."],
];

const basic = [
  ["Recoge la petición", "Fecha, hora, personas y zona solicitadas."],
  ["Pide confirmación", "Aclara que la solicitud quedará pendiente."],
  ["Avisa al restaurante", "El equipo decide la disponibilidad fuera de Alchify."],
  ["Registra la decisión", "Aceptación o rechazo desde la bandeja."],
];

export default function ProductOverview() {
  const [mode, setMode] = useState("Complete");

  return (
    <section id="producto" className="product-overview">
      <div className="site-container">
        <div
          style={{
            borderBottom: "1px solid #11100f",
            paddingBottom: "64px",
            marginBottom: "64px",
          }}
        >
          <span className="alchify-rule-label">Qué es Alchify</span>
          <div className="section-heading" style={{ marginBottom: 0 }}>
            <h2>
              Todas tus reservas,
              <br />
              en un mismo sistema.
            </h2>
            <p>
              Alchify es una plataforma de gestión y automatización de reservas
              para restaurantes. Atiende las solicitudes que llegan por teléfono,
              WhatsApp o directamente desde sala y las centraliza en una única
              operativa, conectando la atención al cliente con la disponibilidad,
              las mesas y la agenda del restaurante.
            </p>
          </div>
        </div>

        <span className="alchify-rule-label">Cómo funciona</span>
        <div className="section-heading">
          <h2>
            Distintas puertas.
            <br />
            La misma sala.
          </h2>
          <p>
            Llamadas, aplicación y WhatsApp comparten la gestión. El recorrido
            cambia según cuánto quieras automatizar.
          </p>
        </div>

        <div className="engine-layout">
          <div className="engine-channels">
            <span>
              <PhoneCall size={18} /> Una llamada
            </span>
            <span>
              <MessageCircle size={18} /> Un WhatsApp
            </span>
            <span>
              <CalendarDays size={18} /> Tu equipo en la app
            </span>
            <ArrowRight className="engine-arrow" size={22} />
          </div>

          <div className="engine-content">
            <div className="engine-heading">
              <span className="eyebrow">Motor de reservas compartido</span>
              <div aria-label="Flujo según el plan">
                {["Complete", "Basic"].map((p) => (
                  <button
                    key={p}
                    aria-pressed={mode === p}
                    onClick={() => setMode(p)}
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>

            <div className="engine-steps">
              {(mode === "Complete" ? complete : basic).map(
                ([title, detail], i) => (
                  <div key={title}>
                    <span className="engine-step-number">0{i + 1}</span>
                    <h3>{title}</h3>
                    <p>{detail}</p>
                  </div>
                ),
              )}
            </div>

            <p className="engine-note">
              <Check size={14} />
              {mode === "Complete"
                ? "Complete automatiza la disponibilidad y la asignación. El chatbot es un complemento opcional."
                : "Basic envía solicitudes pendientes. No asigna mesas ni bloquea capacidad."}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
