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
  ["Entiende la petición", "Fecha, hora, personas, zona y cualquier detalle relevante."],
  ["Comprueba disponibilidad", "Consulta el hueco real y encuentra una mesa o combinación válida."],
  ["Ejecuta la gestión", "Crea, modifica o cancela la reserva siguiendo las reglas del restaurante."],
  ["Actualiza todo", "Deja agenda, mesas y confirmación sincronizadas en el mismo sistema."],
];

const basic = [
  ["Recoge la petición", "Fecha, hora, personas y zona solicitadas."],
  ["Confirma los datos", "Comprueba con el cliente que la solicitud es correcta."],
  ["La envía al restaurante", "El equipo decide disponibilidad y asignación desde la bandeja."],
  ["Registra la respuesta", "Aceptación o rechazo quedan guardados en Alchify."],
];

const assistantCapabilities = [
  "Mantiene una conversación natural con IA generativa",
  "Consulta disponibilidad y asigna una o varias mesas",
  "Crea, modifica y cancela reservas durante la conversación",
  "Responde dudas usando la información configurada del restaurante",
];

export default function ProductOverview() {
  const [mode, setMode] = useState("Complete");

  return (
    <section id="producto" className="product-overview">
      <div className="site-container">
        <span className="alchify-rule-label">Producto</span>
        <div className="section-heading" style={{ marginBottom: "36px" }}>
          <h2>
            Las reservas se gestionan.
            <br />
            Tu equipo solo las supervisa.
          </h2>
          <p>
            Alchify es un sistema completo de gestión automatizada de reservas.
            Los asistentes con IA atienden por teléfono y WhatsApp, consultan la
            disponibilidad, aplican las reglas del restaurante y actualizan la
            agenda y las mesas. Desde la aplicación, el equipo puede revisar o
            modificar cualquier reserva cuando lo necesite.
          </p>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(0, 1.05fr) minmax(320px, 0.95fr)",
            background: "#11100f",
            color: "#fffaf3",
            border: "1px solid #11100f",
            marginBottom: "56px",
          }}
        >
          <div style={{ padding: "clamp(30px, 4vw, 52px)" }}>
            <span className="eyebrow" style={{ color: "#ff5a1f" }}>
              Automatización desde la primera conversación
            </span>
            <h3
              style={{
                fontFamily: "Outfit, sans-serif",
                fontSize: "clamp(32px, 3.4vw, 54px)",
                lineHeight: 0.98,
                margin: "18px 0 22px",
                maxWidth: "760px",
              }}
            >
              Atiende, decide y actúa sobre la reserva en tiempo real.
            </h3>
            <p
              style={{
                maxWidth: "760px",
                color: "rgba(255,250,243,.72)",
                lineHeight: 1.7,
              }}
            >
              El asistente de llamadas utiliza IA generativa y voz
              hiperrealista para mantener una conversación fluida con el
              cliente. Mientras habla, puede consultar el sistema y ejecutar la
              gestión necesaria sin depender de una persona del restaurante.
            </p>
          </div>

          <div
            style={{
              borderLeft: "1px solid rgba(255,255,255,.22)",
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
            }}
          >
            {assistantCapabilities.map((item, index) => (
              <div
                key={item}
                style={{
                  padding: "28px",
                  borderBottom:
                    index < 2 ? "1px solid rgba(255,255,255,.22)" : "none",
                  borderRight:
                    index % 2 === 0 ? "1px solid rgba(255,255,255,.22)" : "none",
                }}
              >
                <span
                  style={{
                    color: "#ff5a1f",
                    fontSize: "12px",
                    fontWeight: 800,
                  }}
                >
                  0{index + 1}
                </span>
                <p
                  style={{
                    margin: "10px 0 0",
                    fontWeight: 700,
                    lineHeight: 1.45,
                  }}
                >
                  {item}
                </p>
              </div>
            ))}
          </div>
        </div>

        <span className="alchify-rule-label">Cómo funciona</span>
        <div className="section-heading">
          <h2>
            Una sola lógica,
            <br />
            llegue por donde llegue la reserva.
          </h2>
          <p>
            Teléfono, WhatsApp y aplicación trabajan sobre la misma
            disponibilidad y el mismo mapa de mesas. La reserva entra por un
            canal y Alchify se encarga de que todo lo demás quede actualizado.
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
                ? "En Complete, la gestión y la asignación se ejecutan automáticamente; el equipo puede intervenir desde la app en cualquier momento."
                : "En Basic, el asistente recoge la solicitud y el restaurante toma la decisión final desde la bandeja."}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
