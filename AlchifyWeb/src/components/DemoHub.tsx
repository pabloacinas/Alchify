"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRef, useState } from "react";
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
    id: "app",
    label: "Alchify App",
    detail: "Explora agenda y mesas",
    icon: CalendarDays,
    href: "/aplicacion#inicio",
  },
  {
    id: "llamada",
    label: "Llamadas",
    detail: "Sigue una gestión por voz",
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
] as const;

export default function DemoHub() {
  const [active, setActive] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  return (
    <section className="demo-section" id="demostracion">
      <div className="site-container">
        <span className="alchify-rule-label">Demo</span>
        <div className="section-heading">
          <h2>
            Mira cómo funciona
            <br />
            <em>antes de hablar con nosotros.</em>
          </h2>
          <p>
            Recorre la aplicación, sigue una gestión atendida por voz o comprueba
            cómo se tramita una reserva por WhatsApp. También puedes probar el
            sistema en directo, como lo haría un cliente real.
          </p>
        </div>

        <DemoContact />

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
            {i === 0 ? (
              <AppDemo compact />
            ) : active === i ? (
              i === 1 ? <CallDemo /> : <ChatDemo />
            ) : null}
          </div>
        ))}

        <div className="demo-section-footer">
          <span>Datos ficticios · Demo interactiva · Sin registro</span>
          <Link href={tabs[active].href}>
            Ver más sobre {tabs[active].label} <ArrowUpRight size={16} />
          </Link>
        </div>
      </div>
    </section>
  );
}
