"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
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

const tabs = [
  {
    id: "llamada",
    label: "Llamadas",
    detail: "Escucha situaciones reales",
    icon: PhoneCall,
    href: "/asistente-llamadas#inicio",
  },
  {
    id: "whatsapp",
    label: "WhatsApp",
    detail: "Prueba una conversación",
    icon: MessageCircle,
    href: "/whatsapp#inicio",
  },
  {
    id: "app",
    label: "Alchify App",
    detail: "Explora agenda y mesas",
    icon: CalendarDays,
    href: "/aplicacion#inicio",
  },
] as const;

export default function DemoHub() {
  const [active, setActive] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  useEffect(() => {
    const selectDemo = (requestedDemo: string | null) => {
      const index = tabs.findIndex((tab) => tab.id === requestedDemo);
      if (index >= 0) setActive(index);
    };
    const handleDemoChange = (event: Event) => {
      selectDemo((event as CustomEvent<string | null>).detail);
    };
    const timer = window.setTimeout(() => {
      selectDemo(new URLSearchParams(window.location.search).get("demo"));
    }, 0);

    window.addEventListener("alchify-demo", handleDemoChange);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("alchify-demo", handleDemoChange);
    };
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
            Habla directamente con Alchify como lo haría cualquier cliente.
            Pregunta si hay mesa, modifica una reserva, consulta la carta o
            intenta cancelar: el sistema responderá y actuará en tiempo real.
          </p>
        </div>

        <DemoContact />

        <div className="demo-proof-row" aria-label="Características de la demostración">
          <span><strong>01</strong> Llama al sistema real</span>
          <span><strong>02</strong> Escríbele por WhatsApp</span>
          <span><strong>03</strong> Escucha situaciones completas</span>
          <span><strong>04</strong> Explora la aplicación</span>
        </div>

        <div
          className="demo-hub-tabs"
          role="tablist"
          aria-label="Demostraciones de Alchify"
        >
          {tabs.map(({ id, label, detail, icon: Icon }, i) => (
            <button
              key={id}
              ref={(el) => {
                buttons.current[i] = el;
              }}
              role="tab"
              id={`demo-tab-${id}`}
              aria-selected={active === i}
              aria-controls={`demo-panel-${id}`}
              tabIndex={active === i ? 0 : -1}
              onClick={() => setActive(i)}
              onKeyDown={(e) => {
                let next = active;
                if (e.key === "ArrowRight") next = (active + 1) % tabs.length;
                else if (e.key === "ArrowLeft") next = (active + tabs.length - 1) % tabs.length;
                else if (e.key === "Home") next = 0;
                else if (e.key === "End") next = tabs.length - 1;
                else return;
                e.preventDefault();
                setActive(next);
                buttons.current[next]?.focus();
              }}
            >
              <Icon size={20} />
              <span>
                <strong>{label}</strong>
                <small>{detail}</small>
              </span>
              <ArrowUpRight size={18} />
            </button>
          ))}
        </div>

        {tabs.map((tab, i) => (
          <div
            key={tab.id}
            role="tabpanel"
            id={`demo-panel-${tab.id}`}
            aria-labelledby={`demo-tab-${tab.id}`}
            hidden={active !== i}
            tabIndex={0}
          >
            {active === i ? (
              tab.id === "llamada" ? <CallDemo /> : tab.id === "whatsapp" ? <ChatDemo /> : <AppDemo compact />
            ) : null}
          </div>
        ))}

        <div className="demo-section-footer">
          <span>Sistema real · Sin registro · Los ejemplos usan datos ficticios</span>
          <Link href={tabs[active].href}>
            Ver más sobre {tabs[active].label} <ArrowUpRight size={16} />
          </Link>
        </div>
      </div>
    </section>
  );
}
