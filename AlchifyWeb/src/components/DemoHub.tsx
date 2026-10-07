"use client";
import dynamic from "next/dynamic";
import { useEffect } from "react";
import {
  CalendarDays,
  MessageCircle,
  PhoneCall,
} from "lucide-react";
import AppDemo from "./AppDemo";
import DemoContact from "./DemoContact";

const CallDemo = dynamic(() => import("./CallDemo"), {
  loading: () => <p className="demo-loading">Cargando el ejemplo de llamada…</p>,
});
const ChatDemo = dynamic(() => import("./ChatDemo"), {
  loading: () => <p className="demo-loading">Cargando la conversación…</p>,
});

const channels = [
  {
    id: "llamada",
    label: "Llamadas",
    detail: "Escucha cómo Alchify atiende consultas y gestiona reservas por teléfono.",
    icon: PhoneCall,
  },
  {
    id: "whatsapp",
    label: "WhatsApp",
    detail: "Explora cómo el asistente responde y gestiona reservas por conversación.",
    icon: MessageCircle,
  },
  {
    id: "app",
    label: "Alchify App",
    detail: "Explora los planos de sala, la agenda, la analítica y los avisos del restaurante.",
    icon: CalendarDays,
  },
] as const;

export default function DemoHub() {
  useEffect(() => {
    // Preserve previously shared URLs for the former demo tabs.
    const requestedDemo = new URLSearchParams(window.location.search).get("demo");
    if (channels.some((channel) => channel.id === requestedDemo)) {
      document.getElementById(`demo-${requestedDemo}`)?.scrollIntoView();
    }
  }, []);

  return (
    <section className="demo-section" id="demostracion">
      <div className="site-container">
        <span className="alchify-rule-label">Demo</span>
        <div className="section-heading">
          <h2>
            No te lo contamos.
            <br />
            <em>Pruébalo.</em>
          </h2>
          <p>
            Explora ejemplos de llamadas, conversaciones de WhatsApp y la
            aplicación del restaurante sin necesidad de registrarte.
          </p>
        </div>

        {channels.map(({ id, label, detail, icon: Icon }, index) => (
          <section
            key={id}
            className="demo-channel"
            id={`demo-${id}`}
            aria-labelledby={`demo-heading-${id}`}
          >
            <div className="demo-channel-heading">
              <div>
                <span className="alchify-rule-label">0{index + 1}</span>
                <h3 id={`demo-heading-${id}`}><Icon size={28} aria-hidden="true" />{label}</h3>
              </div>
              <p>{detail}</p>
            </div>
            {id === "llamada" ? (
              <><DemoContact /><CallDemo /></>
            ) : id === "whatsapp" ? <ChatDemo /> : <AppDemo compact />}
          </section>
        ))}

        <div className="demo-section-footer">
          <span>Demos interactivas · Sin registro · Los ejemplos usan datos ficticios</span>
        </div>
      </div>
    </section>
  );
}
