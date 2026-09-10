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
  ["Gestiona la reserva", "Crea, modifica o cancela siguiendo las reglas del restaurante."],
  ["Deja todo registrado", "Actualiza la agenda y envía la confirmación por el canal configurado."],
];

const basic = [
  ["Recoge la petición", "Fecha, hora, personas y zona solicitadas."],
  ["Confirma los datos", "Comprueba con el cliente que la solicitud es correcta."],
  ["La envía al restaurante", "El equipo decide la disponibilidad y la asignación."],
  ["Registra la respuesta", "Aceptación o rechazo desde la bandeja de solicitudes."],
];

const assistantCapabilities = [
  "Consulta disponibilidad en tiempo real",
  "Asigna una o varias mesas",
  "Crea, modifica y cancela reservas",
  "Responde dudas con el contexto del restaurante",
];

export default function ProductOverview() {
  const [mode, setMode] = useState("Complete");

  return (
    <section id="producto" className="product-overview">
      <div className="site-container">
        <span className="alchify-rule-label">Producto</span>
        <div className="section-heading" style={{ marginBottom: "44px" }}>
          <h2>
            Un sistema de reservas
            <br />
            que también atiende por ti.
          </h2>
          <p>
            Alchify reúne la atención al cliente y la operativa de reservas en
            un mismo sistema. Las llamadas, WhatsApp y el trabajo del equipo
            comparten disponibilidad, mesas y agenda, sin duplicar información
            ni depender de procesos separados.
          </p>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(0, 1.05fr) minmax(320px, 0.95fr)",
            background: "#11100f",
            color: "#fffaf3",
            border: "1px solid #11100f",
            marginBottom: "64px",
          }}
        >
          <div style={{ padding: "clamp(28px, 4vw, 52px)" }}>
            <span className="eyebrow" style={{ color: "#ff5a1f" }}>
              El asistente de llamadas es el núcleo de Alchify
            </span>
            <h3
              style={{
                fontFamily: "Outfit, sans-serif",
                fontSize: "clamp(32px, 3.6vw, 56px)",
                lineHeight: 0.98,
                margin: "18px 0 22px",
                maxWidth: "760px",
              }}
            >
              Una conversación natural. Una gestión completa.
            </h3>
            <p style={{ maxWidth: "760px", color: "rgba(255,250,243,.7)", lineHeight: 1.7 }}>
              Alchi utiliza IA generativa y una voz hiperrealista para mantener
              conversaciones fluidas, entender lo que necesita cada cliente y
              actuar sobre el sistema de reservas mientras habla. No se limita a
              tomar nota: puede resolver la gestión de principio a fin sin que
              una persona tenga que intervenir.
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
                  borderBottom: index < 2 ? "1px solid rgba(255,255,255,.22)" : "none",
                  borderRight: index % 2 === 0 ? "1px solid rgba(255,255,255,.22)" : "none",
                }}
              >
                <span style={{ color: "#ff5a1f", fontSize: "12px", fontWeight: 800 }}>
                  0{index + 1}
                </span>
                <p style={{ margin: "10px 0 0", fontWeight: 700, lineHeight: 1.45 }}>{item}</p>
              </div>
            ))}
          </div>
        </div>

        <span className="alchify-rule-label">Cómo se gestiona una reserva</span>
        <div className="section-heading">
          <h2>
            Entre por donde entre,
            <br />
            termina en el mismo sistema.
          </h2>
          <p>
            El canal cambia, pero la lógica es la misma: entender la petición,
            comprobar el hueco, aplicar las reglas del restaurante y dejar la
            reserva lista para el servicio.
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
                ? "En Complete, Alchify ejecuta la gestión y la asignación automáticamente."
                : "En Basic, el asistente recoge la solicitud y el restaurante toma la decisión final."}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
