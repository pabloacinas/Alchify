"use client";

import Link from "next/link";
import Image from "next/image";
import { useRef, useState } from "react";
import {
  ArrowUpRight,
  CalendarDays,
  ChevronDown,
  CircleHelp,
  Menu,
  MessageCircle,
  PhoneCall,
  PlugZap,
  Rocket,
  Sparkles,
  Download,
  AudioLines,
  X,
} from "lucide-react";

const groups = {
  Demo: [
    { name: "Llamadas", detail: "Escucha una conversación completa", href: "/?demo=llamada#demostracion", icon: PhoneCall },
    { name: "WhatsApp", detail: "Prueba una conversación", href: "/?demo=whatsapp#demostracion", icon: MessageCircle },
    { name: "Alchify App", detail: "Explora agenda y mesas", href: "/?demo=app#demostracion", icon: CalendarDays },
    { name: "Voces", detail: "Escucha las voces del asistente", href: "/#voces", icon: AudioLines },
  ],
  Producto: [
    { name: "El problema", detail: "Por qué las reservas interrumpen el servicio", href: "/#problema", icon: CircleHelp },
    { name: "Calculadora", detail: "Estima el impacto en tu restaurante", href: "/#calculadora-roi", icon: CalendarDays },
    { name: "Cómo funciona", detail: "De una conversación a una reserva", href: "/#como-funciona", icon: Sparkles },
    { name: "Situaciones reales", detail: "Lo que tus clientes preguntan cada día", href: "/#situaciones", icon: MessageCircle },
    { name: "Ecosistema", detail: "Todos los canales, un solo motor", href: "/#ecosistema-alchify", icon: PlugZap },
  ],
  "Cómo funciona": [
    { name: "Número de teléfono", detail: "Un número específico para tus reservas", href: "/#numero-actual", icon: PhoneCall },
    { name: "Puesta en marcha", detail: "Configuramos Alchify contigo", href: "/#puesta-en-marcha", icon: Rocket },
    { name: "Nos adaptamos a ti", detail: "La solución adecuada para tu operativa", href: "/#soluciones", icon: Sparkles },
  ],
  Servicios: [
    { name: "Asistente de llamadas", detail: "Atiende y gestiona por voz", href: "/#servicio-llamadas", icon: PhoneCall },
    { name: "WhatsApp con IA", detail: "Reservas en la conversación", href: "/#servicio-whatsapp", icon: MessageCircle },
    { name: "Alchify App", detail: "Agenda, reservas y mesas", href: "/#servicio-app", icon: CalendarDays },
  ],
  Planes: [
    { name: "Basic", detail: "Atención automatizada", href: "/#plan-basic", icon: PhoneCall },
    { name: "Complete", detail: "Gestión completa de reservas", href: "/#plan-complete", icon: CalendarDays },
    { name: "Enterprise", detail: "Configuración e integraciones a medida", href: "/#plan-enterprise", icon: PlugZap },
  ],
};

const groupDescriptions = {
  Demo: "Pruébalo en acción",
  Producto: "Conoce el sistema",
  "Cómo funciona": "Del número a la puesta en marcha",
  Servicios: "Todo Alchify, un sistema conectado",
  Planes: "Elige cuánto automatizar",
};

const groupLinks = {
  Demo: { href: "/#demostracion", label: "Ver demostración" },
  Producto: { href: "/#problema", label: "Ver el producto" },
  "Cómo funciona": { href: "/#numero-actual", label: "Ver cómo funciona" },
  Servicios: { href: "/#servicios", label: "Ver Todo Alchify" },
  Planes: { href: "/#planes", label: "Comparar planes" },
};

function Dropdown({ name, close }: { name: keyof typeof groups; close: () => void }) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const overview = groupLinks[name];

  return (
    <div
      className="nav-group"
      onPointerEnter={(event) => {
        if (event.pointerType === "mouse") setOpen(true);
      }}
      onPointerLeave={(event) => {
        if (event.pointerType === "mouse" && !event.currentTarget.contains(document.activeElement)) {
          setOpen(false);
        }
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          setOpen(false);
          trigger.current?.focus();
        }
      }}
    >
      <button
        ref={trigger}
        className="nav-trigger"
        aria-expanded={open}
        aria-controls={"nav-" + name}
        onClick={() => setOpen(!open)}
        onKeyDown={(event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            setOpen(true);
          }
        }}
      >
        {name}
        <ChevronDown size={14} className={open ? "rotate-180" : ""} />
      </button>
      <div id={"nav-" + name} className="nav-dropdown" hidden={!open}>
        <p>{groupDescriptions[name]}</p>
        {groups[name].map(({ name: label, detail, href, icon: Icon }) => (
          <Link
            href={href}
            key={label}
            onClick={() => {
              if (name === "Demo" && href.includes("?demo=")) {
                const demo = new URL(href, window.location.origin).searchParams.get("demo");
                window.dispatchEvent(new CustomEvent("alchify-demo", { detail: demo }));
              }
              setOpen(false);
              close();
            }}
          >
            <Icon size={20} />
            <span><strong>{label}</strong><small>{detail}</small></span>
            <ArrowUpRight size={17} />
          </Link>
        ))}
        <Link
          href={overview.href}
          onClick={() => {
            setOpen(false);
            close();
          }}
        >
          {overview.label} <ArrowUpRight size={16} />
        </Link>
      </div>
    </div>
  );
}

export default function Navbar() {
  const [mobile, setMobile] = useState(false);

  return (
    <header
      className="site-nav"
      onKeyDown={(event) => {
        if (event.key === "Escape") setMobile(false);
      }}
    >
      <div className="site-nav-inner">
        <Link href="/#inicio" className="brand" aria-label="Alchify, inicio">
          <Image src="/LogoCircular.png" width={34} height={34} alt="" priority />
          <span>Alchi<span className="brand-accent">fy</span></span>
        </Link>

        <nav aria-label="Navegación principal" className={mobile ? "main-nav is-open" : "main-nav"}>
          <Dropdown name="Demo" close={() => setMobile(false)} />
          <Dropdown name="Producto" close={() => setMobile(false)} />
          <Dropdown name="Cómo funciona" close={() => setMobile(false)} />
          <Dropdown name="Servicios" close={() => setMobile(false)} />
          <Dropdown name="Planes" close={() => setMobile(false)} />
          <Link href="/#faq" onClick={() => setMobile(false)}>
            Preguntas Frecuentes
          </Link>
        </nav>

        <div className="nav-actions">
          <Link className="nav-download" href="/descargar" aria-label="Descargar la aplicación de Alchify para Android">
            <Download size={16} aria-hidden="true" /><span>Descargar app</span>
          </Link>
          <a className="nav-login" href="https://app.alchify.co/login" aria-label="Acceso a sala de Alchify">
            Acceso a sala <ArrowUpRight size={14} />
          </a>
          <button
            className="nav-mobile-toggle"
            aria-expanded={mobile}
            aria-label={mobile ? "Cerrar menú" : "Abrir menú"}
            onClick={() => setMobile(!mobile)}
          >
            {mobile ? <X /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  );
}
