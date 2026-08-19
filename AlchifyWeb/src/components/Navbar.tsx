"use client";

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
    <header className="sticky top-0 z-50 w-full bg-[#0c0c0e]/90 backdrop-blur-md border-b border-amber-500/15 transition-all duration-300">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-20 flex items-center justify-between">
        {/* Brand Logo */}
        <a href="#" className="flex items-center gap-3 group">
          <img src="/LogoCircular.png" alt="Alchify Logo" className="w-10 h-10 object-contain drop-shadow-lg" />
          <span className="font-['Outfit'] font-bold text-2xl tracking-tight text-stone-100">
            Alchi<span className="text-amber-500">fy</span>
          </span>
        </a>

        {/* Desktop Navigation */}
        <nav className="hidden lg:flex items-center gap-8">
          {navLinks.map((link) => (
            <a
              key={link.name}
              href={link.href}
              className="text-sm font-medium text-stone-300 hover:text-amber-400 transition-colors duration-200"
            >
              {link.name}
            </a>
          ))}
        </nav>

        {/* Action CTA */}
        <div className="hidden sm:flex items-center gap-3">
          <a
            href={APP_LOGIN_URL}
            className="inline-flex items-center gap-2 rounded-full border border-amber-500/35 px-4 py-2.5 text-sm font-semibold text-amber-200 transition-colors duration-200 hover:border-amber-400 hover:bg-amber-400/10 hover:text-amber-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#0c0c0e]"
          >
            <LogIn className="h-4 w-4" aria-hidden="true" />
            <span>Acceso de sala</span>
          </a>
          <a
            href="#contacto"
            className="inline-flex items-center gap-2 rounded-full bg-amber-600 px-5 py-2.5 text-sm font-semibold text-amber-950 shadow-md transition-colors duration-200 hover:bg-amber-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-300 focus-visible:ring-offset-2 focus-visible:ring-offset-[#0c0c0e]"
          >
            <span>Solicitar propuesta</span>
            <ArrowRight className="w-4 h-4 text-amber-950" />
          </a>
        </div>

        {/* Mobile Menu Toggle */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="lg:hidden p-2 text-stone-300 hover:text-amber-400 focus:outline-none"
          aria-label="Abrir menú"
        >
          {mobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
        </button>
      </div>

      {/* Mobile dropdown */}
      {mobileMenuOpen && (
        <div className="lg:hidden bg-[#121216] border-b border-amber-500/20 px-4 pt-3 pb-6 space-y-3">
          <nav className="flex flex-col space-y-3">
            {navLinks.map((link) => (
              <a
                key={link.name}
                href={link.href}
                onClick={() => setMobileMenuOpen(false)}
                className="text-base font-medium text-stone-300 hover:text-amber-400 py-1.5 transition-colors"
              >
                {link.name}
              </a>
            ))}
          </nav>
          <div className="pt-4 border-t border-stone-800 flex flex-col gap-3">
            <a
              href={APP_LOGIN_URL}
              onClick={() => setMobileMenuOpen(false)}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-amber-500/35 px-5 py-3 font-semibold text-amber-200 transition-colors hover:border-amber-400 hover:bg-amber-400/10 hover:text-amber-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#121216]"
            >
              <LogIn className="h-4 w-4" aria-hidden="true" />
              Acceso de sala
            </a>
            <a
              href="#contacto"
              onClick={() => setMobileMenuOpen(false)}
              className="w-full rounded-xl bg-amber-600 px-5 py-3 text-center font-semibold text-amber-950 shadow-md transition-colors hover:bg-amber-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-300 focus-visible:ring-offset-2 focus-visible:ring-offset-[#121216]"
            >
              Solicitar propuesta y demostración
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
