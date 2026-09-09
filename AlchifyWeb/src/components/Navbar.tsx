"use client";

import Image from "next/image";
import React, { useEffect, useRef, useState } from "react";
import { ArrowRight, CalendarDays, ChevronDown, LogIn, Menu, MessageCircle, PhoneCall, X } from "lucide-react";

const APP_LOGIN_URL = "https://app.alchify.co/login";

const serviceLinks = [
  {
    name: "Asistente de llamadas",
    description: "Atención y reservas por voz",
    href: "#servicio-llamadas",
    icon: PhoneCall,
  },
  {
    name: "Alchify App",
    description: "Agenda y gestión de sala",
    href: "#servicio-app",
    icon: CalendarDays,
  },
  {
    name: "WhatsApp IA",
    description: "Consultas y reservas por chat",
    href: "#servicio-whatsapp",
    icon: MessageCircle,
  },
];

export default function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [servicesOpen, setServicesOpen] = useState(false);
  const servicesMenuRef = useRef<HTMLDivElement>(null);
  const servicesMobileMenuRef = useRef<HTMLDivElement>(null);

  const navLinks = [
    { name: "Producto", href: "#producto" },
    { name: "Demo", href: "#demostracion" },
    { name: "Calculadora", href: "#calculadora-roi" },
    { name: "Planes", href: "#planes" },
  ];

  useEffect(() => {
    function handlePointerDown(event: PointerEvent) {
      const target = event.target as Node;
      if (!servicesMenuRef.current?.contains(target) && !servicesMobileMenuRef.current?.contains(target)) {
        setServicesOpen(false);
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setServicesOpen(false);
      }
    }

    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  function closeNavigation() {
    setMobileMenuOpen(false);
    setServicesOpen(false);
  }

  return (
    <header className="sticky top-0 z-50 w-full bg-white text-[#11100f] border-b-2 border-[#11100f]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 lg:h-[72px] flex items-center justify-between">
        <a href="#" className="flex items-center gap-3" aria-label="Alchify, inicio">
          <Image src="/LogoCircular.png" alt="" width={36} height={36} className="object-contain lg:w-[38px] lg:h-[38px]" priority />
          <span className="font-['Outfit'] font-extrabold text-[1.55rem] lg:text-2xl tracking-[-0.04em]">
            Alchi<span className="text-[#ff5a1f]">fy</span>
          </span>
        </a>

        <nav className="hidden lg:flex items-center border-x border-black/15 h-full">
          <a href={navLinks[0].href} className="h-full flex items-center px-3 xl:px-5 text-[11px] xl:text-xs font-bold uppercase tracking-[0.08em] border-r border-black/15 hover:bg-[#ff5a1f] transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-[#11100f]">
            {navLinks[0].name}
          </a>

          <div ref={servicesMenuRef} className="relative h-full border-r border-black/15">
            <button
              type="button"
              onClick={() => setServicesOpen((open) => !open)}
              className={`h-full flex items-center gap-1.5 px-3 xl:px-5 text-[11px] xl:text-xs font-bold uppercase tracking-[0.08em] transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-[#11100f] ${servicesOpen ? "bg-[#ff5a1f]" : "hover:bg-[#ff5a1f]"}`}
              aria-expanded={servicesOpen}
              aria-controls="services-desktop-menu"
            >
              Servicios
              <ChevronDown className={`h-3.5 w-3.5 transition-transform ${servicesOpen ? "rotate-180" : ""}`} aria-hidden="true" />
            </button>

            {servicesOpen && (
              <div id="services-desktop-menu" className="absolute left-0 top-full w-[320px] border-2 border-t-0 border-[#11100f] bg-white">
                <div className="border-b border-black/20 bg-[#fffaf3] px-4 py-2 text-[10px] font-extrabold uppercase tracking-[0.12em] text-black/60">
                  Nuestros 3 servicios
                </div>
                {serviceLinks.map((service) => {
                  const Icon = service.icon;
                  return (
                    <a
                      key={service.name}
                      href={service.href}
                      onClick={() => setServicesOpen(false)}
                      className="group flex items-center gap-3 border-b border-black/20 px-4 py-3.5 last:border-b-0 hover:bg-[#ff5a1f] focus-visible:bg-[#ff5a1f] focus-visible:outline-none"
                    >
                      <span className="grid h-9 w-9 shrink-0 place-items-center border border-[#11100f] bg-white">
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <span className="min-w-0">
                        <span className="block text-sm font-extrabold normal-case tracking-normal">{service.name}</span>
                        <span className="mt-0.5 block text-xs font-medium normal-case tracking-normal text-black/60 group-hover:text-black">{service.description}</span>
                      </span>
                      <ArrowRight className="ml-auto h-4 w-4 shrink-0 transition-transform group-hover:translate-x-1" aria-hidden="true" />
                    </a>
                  );
                })}
              </div>
            )}
          </div>

          {navLinks.slice(1).map((link) => (
            <a key={link.name} href={link.href} className="h-full flex items-center px-3 xl:px-5 text-[11px] xl:text-xs font-bold uppercase tracking-[0.08em] border-r border-black/15 hover:bg-[#ff5a1f] transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-[#11100f]">
              {link.name}
            </a>
          ))}
        </nav>

        <div className="hidden lg:flex items-center gap-2">
          <a href={APP_LOGIN_URL} className="inline-flex items-center gap-2 border-2 border-[#11100f] px-4 py-2.5 text-sm font-bold hover:bg-[#11100f] hover:text-white transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#ff5a1f]">
            <LogIn className="h-4 w-4" aria-hidden="true" />
            <span>Acceso de sala</span>
          </a>
          <a href="#contacto" className="inline-flex items-center gap-2 border-2 border-[#11100f] bg-[#ff5a1f] px-5 py-2.5 text-sm font-extrabold hover:bg-white transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#ff5a1f]">
            <span>Solicitar propuesta</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </a>
        </div>

        <div className="lg:hidden flex items-center gap-3">
          <a href={APP_LOGIN_URL} className="text-sm font-extrabold border-b-2 border-[#11100f] pb-1">
            Acceder
          </a>
          <button
            onClick={() => {
              setMobileMenuOpen((open) => !open);
              setServicesOpen(false);
            }}
            className="w-12 h-12 inline-flex items-center justify-center border-2 border-[#11100f] hover:bg-[#ff5a1f]"
            aria-label={mobileMenuOpen ? "Cerrar menú" : "Abrir menú"}
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <div className="lg:hidden bg-white border-t-2 border-[#11100f] px-4 py-4">
          <nav className="flex flex-col border-2 border-[#11100f]">
            <a href={navLinks[0].href} onClick={closeNavigation} className="px-4 py-3 text-sm font-bold uppercase tracking-[0.08em] border-b border-black/20 hover:bg-[#ff5a1f] focus-visible:bg-[#ff5a1f] focus-visible:outline-none">
              {navLinks[0].name}
            </a>

            <div ref={servicesMobileMenuRef} className="border-b border-black/20">
              <button
                type="button"
                onClick={() => setServicesOpen((open) => !open)}
                className={`flex w-full items-center justify-between px-4 py-3 text-sm font-bold uppercase tracking-[0.08em] focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-[#11100f] ${servicesOpen ? "bg-[#ff5a1f]" : "hover:bg-[#ff5a1f]"}`}
                aria-expanded={servicesOpen}
                aria-controls="services-mobile-menu"
              >
                Servicios
                <ChevronDown className={`h-4 w-4 transition-transform ${servicesOpen ? "rotate-180" : ""}`} aria-hidden="true" />
              </button>

              {servicesOpen && (
                <div id="services-mobile-menu" className="border-t border-black/20 bg-[#fffaf3]">
                  {serviceLinks.map((service) => {
                    const Icon = service.icon;
                    return (
                      <a key={service.name} href={service.href} onClick={closeNavigation} className="flex min-h-12 items-center gap-3 border-b border-black/15 px-4 py-2.5 last:border-b-0 hover:bg-white focus-visible:bg-white focus-visible:outline-none">
                        <Icon className="h-4 w-4 shrink-0 text-[#ff5a1f]" aria-hidden="true" />
                        <span className="text-sm font-extrabold">{service.name}</span>
                        <ArrowRight className="ml-auto h-4 w-4" aria-hidden="true" />
                      </a>
                    );
                  })}
                </div>
              )}
            </div>

            {navLinks.slice(1).map((link) => (
              <a key={link.name} href={link.href} onClick={closeNavigation} className="px-4 py-3 text-sm font-bold uppercase tracking-[0.08em] border-b border-black/20 last:border-b-0 hover:bg-[#ff5a1f] focus-visible:bg-[#ff5a1f] focus-visible:outline-none">
                {link.name}
              </a>
            ))}
          </nav>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-3">
            <a href={APP_LOGIN_URL} onClick={closeNavigation} className="flex items-center justify-center gap-2 border-2 border-[#11100f] px-5 py-3 font-bold">
              <LogIn className="h-4 w-4" aria-hidden="true" /> Acceso de sala
            </a>
            <a href="#contacto" onClick={closeNavigation} className="border-2 border-[#11100f] bg-[#ff5a1f] px-5 py-3 text-center font-extrabold">
              Solicitar propuesta
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
