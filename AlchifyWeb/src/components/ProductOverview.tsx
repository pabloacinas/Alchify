"use client";

import { useState } from "react";
import {
  ArrowRight,
  CalendarDays,
  Check,
  MessageCircle,
  PhoneCall,
} from "lucide-react";

const automated = [
  ["Entiende la petición", "Fecha, hora, personas, zona y cualquier detalle relevante."],
  ["Comprueba disponibilidad", "Consulta el hueco real y encuentra una mesa o combinación válida."],
  ["Ejecuta la gestión", "Crea, modifica o cancela la reserva siguiendo las reglas del restaurante."],
  ["Actualiza todo", "Deja agenda, mesas y confirmación sincronizadas en el mismo sistema."],
];

const manual = [
  ["Consulta la agenda", "Revisa las reservas por fecha, servicio y zona."],
  ["Gestiona disponibilidad", "Organiza las zonas y mesas del restaurante."],
  ["Gestiona la reserva", "El equipo crea, modifica o cancela desde la aplicación."],
  ["Consulta los informes", "Revisa las estadísticas de reservas y ocupación."],
];

const assistantCapabilities = [
  "Mantiene una conversación natural con IA generativa",
  "Consulta disponibilidad y asigna una o varias mesas",
  "Crea, modifica y cancela reservas durante la conversación",
  "Responde dudas usando la información configurada del restaurante",
];

export default function ProductOverview() {
  const [mode, setMode] = useState("Alchify AI");

  return (
    <section id="producto" className="product-overview">
      <div className="site-container">
        <span className="alchify-rule-label">Producto</span>
        <div className="section-heading product-overview-heading">
          <h2>
            Las reservas se gestionan.
            <br />
            Tu equipo solo las supervisa.
          </h2>
          <p>
            Alchify App reúne la gestión completa de reservas y mesas.
            Alchify AI añade el asistente de llamadas y la gestión automática.
            El asistente de WhatsApp y las confirmaciones por SMS se contratan
            como complementos independientes.
          </p>
        </div>

        <div className="product-automation">
          <div className="product-automation-copy">
            <span className="eyebrow">Automatización desde la primera conversación</span>
            <h3>Atiende, decide y actúa sobre la reserva en tiempo real.</h3>
            <p>
              El asistente de llamadas utiliza IA generativa y voz
              hiperrealista para mantener una conversación fluida con el
              cliente. Mientras habla, puede consultar el sistema y ejecutar la
              gestión necesaria sin depender de una persona del restaurante.
            </p>
          </div>

          <div className="product-automation-capabilities">
            {assistantCapabilities.map((item, index) => (
              <div key={item}>
                <span>0{index + 1}</span>
                <p>{item}</p>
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
            <span><PhoneCall size={18} /> Una llamada</span>
            <span><MessageCircle size={18} /> Un WhatsApp</span>
            <span><CalendarDays size={18} /> Tu equipo en la app</span>
            <ArrowRight className="engine-arrow" size={22} />
          </div>

          <div className="engine-content">
            <div className="engine-heading">
              <span className="eyebrow">Motor de reservas compartido</span>
              <div aria-label="Flujo según el plan">
                {["Alchify AI", "Alchify App"].map((plan) => (
                  <button
                    key={plan}
                    aria-pressed={mode === plan}
                    onClick={() => setMode(plan)}
                  >
                    {plan}
                  </button>
                ))}
              </div>
            </div>

            <div className="engine-steps">
              {(mode === "Alchify AI" ? automated : manual).map(([title, detail], index) => (
                <div key={title}>
                  <span className="engine-step-number">0{index + 1}</span>
                  <h3>{title}</h3>
                  <p>{detail}</p>
                </div>
              ))}
            </div>

            <p className="engine-note">
              <Check size={14} />
              {mode === "Alchify AI"
                ? "Alchify AI gestiona las reservas y asigna las mesas automáticamente."
                : "Alchify App incluye agenda, disponibilidad, zonas, mesas y plano interactivo para gestionar las reservas."}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
