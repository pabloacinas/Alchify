"use client";

import Image from "next/image";
import React, { useState } from "react";
import { Menu, X, ArrowRight, LogIn } from "lucide-react";

const APP_LOGIN_URL = "https://app.alchify.co/login";

export default function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navLinks = [
    { name: "Producto", href: "#producto" },
    { name: "Calculadora", href: "#calculadora-roi" },
    { name: "Cómo funciona", href: "#como-funciona" },
    { name: "Voz", href: "#voces" },
    { name: "Demostración", href: "#demostracion" },
  ];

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
          {navLinks.map((link) => (
            <a key={link.name} href={link.href} className="h-full flex items-center px-5 text-xs font-bold uppercase tracking-[0.09em] border-r border-black/15 first:border-l hover:bg-[#ff5a1f] transition-colors">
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
            onClick={() => setMobileMenuOpen((open) => !open)}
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
            {navLinks.map((link) => (
              <a key={link.name} href={link.href} onClick={() => setMobileMenuOpen(false)} className="px-4 py-3 text-sm font-bold uppercase tracking-[0.08em] border-b border-black/20 last:border-b-0 hover:bg-[#ff5a1f]">
                {link.name}
              </a>
            ))}
          </nav>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-3">
            <a href={APP_LOGIN_URL} onClick={() => setMobileMenuOpen(false)} className="flex items-center justify-center gap-2 border-2 border-[#11100f] px-5 py-3 font-bold">
              <LogIn className="h-4 w-4" aria-hidden="true" /> Acceso de sala
            </a>
            <a href="#contacto" onClick={() => setMobileMenuOpen(false)} className="border-2 border-[#11100f] bg-[#ff5a1f] px-5 py-3 text-center font-extrabold">
              Solicitar propuesta y demostración
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
