"use client";

import Link from "next/link";
import Image from "next/image";
import { useRef, useState } from "react";
import {
  ArrowUpRight,
  Building2,
  CalendarDays,
  ChevronDown,
  Menu,
  MessageCircle,
  Network,
  PhoneCall,
  PlugZap,
  Smartphone,
  X,
} from "lucide-react";

const groups = {
  Servicios: [
    { name: "Asistente de llamadas", detail: "Atiende y gestiona por voz", href: "/asistente-llamadas#inicio", icon: PhoneCall },
    { name: "WhatsApp con IA", detail: "Reservas en la conversación", href: "/whatsapp#inicio", icon: MessageCircle },
    { name: "Alchify App", detail: "Agenda, reservas y mesas", href: "/aplicacion#inicio", icon: CalendarDays },
  ],
  Soluciones: [
    { name: "Un restaurante", detail: "Toda la gestión en un sistema", href: "/#caso-restaurante", icon: Building2 },
    { name: "Grupos", detail: "Una operativa por ubicación", href: "/#caso-grupos", icon: Network },
    { name: "Integraciones", detail: "Con tu software actual", href: "/#caso-integracion", icon: PlugZap },
  ],
};

function Dropdown({ name, close }: { name: keyof typeof groups; close: () => void }) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);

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
        <p>{name === "Servicios" ? "Un sistema conectado" : "Para cada operativa"}</p>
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
          href={name === "Servicios" ? "/#servicios" : "/#soluciones"}
          onClick={() => {
            setOpen(false);
            close();
          }}
        >
          Ver todo <ArrowUpRight size={16} />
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
          <Link href="/#como-funciona" onClick={() => setMobile(false)}>Producto</Link>
          <Dropdown name="Servicios" close={() => setMobile(false)} />
          <Link href="/#demostracion" onClick={() => setMobile(false)}>Demo</Link>
          <Dropdown name="Soluciones" close={() => setMobile(false)} />
          <Link href="/#planes" onClick={() => setMobile(false)}>Planes</Link>
          <Link href="/#calculadora-roi" onClick={() => setMobile(false)}>Calculadora</Link>
        </nav>

        <div className="nav-actions">
          <Link className="nav-download" href="/descargar" aria-label="Descargar Alchify para Android">
            <Smartphone size={16} aria-hidden="true" /><span>Android</span>
          </Link>
          <a className="nav-login" href="https://app.alchify.co/login">
            Acceder <ArrowUpRight size={14} />
          </a>
          <Link className="button button-dark nav-contact" href="/#contacto">
            Hablemos <ArrowUpRight size={16} />
          </Link>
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
