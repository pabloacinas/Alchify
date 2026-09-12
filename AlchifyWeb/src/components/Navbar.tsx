"use client";

import Link from "next/link";
import Image from "next/image";
import { useRef, useState } from "react";
import {
  ArrowUpRight,
  CalendarDays,
  ChevronDown,
  Menu,
  MessageCircle,
  PhoneCall,
  Smartphone,
  X,
} from "lucide-react";

const groups = {
  Servicios: [
    {
      name: "Alchify App",
      detail: "El centro de tu sala",
      href: "/aplicacion#inicio",
      icon: CalendarDays,
    },
    {
      name: "Asistente de llamadas",
      detail: "Una conversación. Una reserva.",
      href: "/asistente-llamadas#inicio",
      icon: PhoneCall,
    },
    {
      name: "WhatsApp IA",
      detail: "Reservas en la conversación",
      href: "/whatsapp#inicio",
      icon: MessageCircle,
    },
  ],
  Planes: [
    {
      name: "Basic",
      detail: "Tú decides cada solicitud",
      href: "/#plan-basic",
      icon: CalendarDays,
    },
    {
      name: "Complete",
      detail: "Automatiza la gestión de reservas",
      href: "/#plan-complete",
      icon: CalendarDays,
    },
    {
      name: "Integrated",
      detail: "Con tu software de reservas",
      href: "/#plan-integrated",
      icon: CalendarDays,
    },
  ],
};
function Dropdown({
  name,
  close,
}: {
  name: keyof typeof groups;
  close: () => void;
}) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return (
    <div
      className="nav-group"
      onPointerEnter={(e) => {
        if (e.pointerType === "mouse") setOpen(true);
      }}
      onPointerLeave={(e) => {
        if (
          e.pointerType === "mouse" &&
          !e.currentTarget.contains(document.activeElement)
        )
          setOpen(false);
      }}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          setOpen(false);
          trigger.current?.focus();
        }
      }}
    >
      <button
        ref={trigger}
        className="nav-trigger"
        aria-expanded={open}
        aria-controls={`nav-${name}`}
        onClick={() => setOpen(!open)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setOpen(true);
          }
        }}
      >
        {name}
        <ChevronDown size={14} className={open ? "rotate-180" : ""} />
      </button>
      <div id={`nav-${name}`} className="nav-dropdown" hidden={!open}>
        <p>
          {name === "Servicios"
            ? "Un sistema conectado"
            : "A tu manera de trabajar"}
        </p>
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
            <span>
              <strong>{label}</strong>
              <small>{detail}</small>
            </span>
            <ArrowUpRight size={17} />
          </Link>
        ))}
        {name === "Planes" && (
          <Link
            href="/#planes"
            onClick={() => {
              setOpen(false);
              close();
            }}
          >
            Comparar todos los planes <ArrowUpRight size={16} />
          </Link>
        )}
      </div>
    </div>
  );
}
export default function Navbar() {
  const [mobile, setMobile] = useState(false);
  return (
    <header
      className="site-nav"
      onKeyDown={(e) => {
        if (e.key === "Escape") setMobile(false);
      }}
    >
      <div className="site-nav-inner">
        <Link href="/" className="brand" aria-label="Alchify, inicio">
          <Image
            src="/LogoCircular.png"
            width={34}
            height={34}
            alt=""
            priority
          />
          <span>
            Alchi<span className="brand-accent">fy</span>
          </span>
        </Link>
        <nav
          aria-label="Navegación principal"
          className={mobile ? "main-nav is-open" : "main-nav"}
        >
          <Link href="/#producto" onClick={() => setMobile(false)}>
            Producto
          </Link>
          <Dropdown name="Servicios" close={() => setMobile(false)} />
          <Link href="/#demostracion" onClick={() => setMobile(false)}>
            Demo
          </Link>
          <Dropdown name="Planes" close={() => setMobile(false)} />
          <Link href="/#calculadora-roi" onClick={() => setMobile(false)}>
            Calculadora
          </Link>
        </nav>
        <div className="nav-actions">
          <Link
            className="nav-download"
            href="/descargar"
            aria-label="Descargar Alchify para Android"
          >
            <Smartphone size={16} aria-hidden="true" />
            <span>Android</span>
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
