"use client";

import Link from "next/link";
import Image from "next/image";
import { useRef, useState } from "react";
import { SHOW_PUBLIC_COMMERCIAL_INFO } from "@/lib/public-commercial";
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
    { name: "Llamadas", detail: "Escucha una conversación completa", href: "/#demo-llamada", icon: PhoneCall },
    { name: "WhatsApp", detail: "Prueba una conversación", href: "/#demo-whatsapp", icon: MessageCircle },
    { name: "Alchify App", detail: "Explora agenda y mesas", href: "/#demo-app", icon: CalendarDays },
    { name: "Voces", detail: "Escucha las voces del asistente", href: "/#voces", icon: AudioLines },
  ],
  Producto: [
    { name: "El problema", detail: "Por qué las reservas interrumpen el servicio", href: "/#problema", icon: CircleHelp },
    { name: "Calculadora de oportunidades", detail: "Estima el impacto en tu restaurante", href: "/#calculadora-roi", icon: CalendarDays },
    { name: "Cómo funciona Alchify", detail: "De una conversación a una reserva", href: "/#como-funciona", icon: Sparkles },
    { name: "Situaciones reales", detail: "Lo que tus clientes preguntan cada día", href: "/#situaciones", icon: MessageCircle },
    { name: "Puesta en marcha", detail: "Configuramos Alchify contigo", href: "/#puesta-en-marcha", icon: Rocket },
  ],
  Planes: [
    { name: "Alchify App", detail: "Gestión completa de reservas", href: "/#plan-app", icon: CalendarDays },
    { name: "Alchify AI", detail: "Llamadas y reservas automáticas", href: "/#plan-ai", icon: PhoneCall },
    { name: "Enterprise", detail: "Configuración e integraciones a medida", href: "/#plan-enterprise", icon: PlugZap },
  ],
};

const groupDescriptions = {
  Demo: "Pruébalo en acción",
  Producto: "Conoce el sistema",
  Planes: "Elige cuánto automatizar",
};

const groupLinks = {
  Demo: { href: "/#demostracion", label: "Ver demostración" },
  Producto: { href: "/#problema", label: "Ver el producto" },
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
          {SHOW_PUBLIC_COMMERCIAL_INFO && <Dropdown name="Planes" close={() => setMobile(false)} />}
          <Link href="/#faq" onClick={() => setMobile(false)}>
            Preguntas Frecuentes
          </Link>
          <Link href="/#contacto" onClick={() => setMobile(false)}>
            Contacto
          </Link>
        </nav>

        <div className="nav-actions">
          <Link className="nav-download" href="/descargar#descarga" onClick={() => setMobile(false)} aria-label="Descargar la aplicación de Alchify para Android">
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
