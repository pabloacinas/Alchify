"use client";

import React, { useState } from "react";
import { PhoneCall, Menu, X, ArrowRight } from "lucide-react";

export default function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navLinks = [
    { name: "El Problema", href: "#problema" },
    { name: "Funcionalidades", href: "#funcionalidades" },
    { name: "Demostración", href: "#demostracion" },
    { name: "Personalización", href: "#personalizacion" },
    { name: "Integraciones", href: "#integraciones" },
    { name: "FAQ", href: "#faq" },
  ];

  return (
    <header className="sticky top-0 z-50 w-full bg-[#0c0c0e]/90 backdrop-blur-md border-b border-amber-500/15 transition-all duration-300">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-20 flex items-center justify-between">
        {/* Brand Logo */}
        <a href="#" className="flex items-center gap-3 group">
          <div className="w-10 h-10 rounded-full bg-gradient-to-br from-amber-600 to-amber-800 flex items-center justify-center shadow-lg shadow-amber-900/30 group-hover:scale-105 transition-transform">
            <PhoneCall className="w-5 h-5 text-stone-100" />
          </div>
          <div>
            <span className="font-['Outfit'] font-bold text-2xl tracking-tight text-stone-100">
              Alchi
            </span>
            <span className="block text-[10px] uppercase tracking-widest text-amber-500/80 font-medium">
              Inteligencia Hostelera
            </span>
          </div>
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
        <div className="hidden sm:flex items-center gap-4">
          <a
            href="#demostracion"
            className="text-xs font-semibold uppercase tracking-wider text-amber-500 hover:text-amber-400 px-3 py-2 transition-colors"
          >
            Escuchar demo
          </a>
          <a
            href="#contacto"
            className="inline-flex items-center gap-2 bg-gradient-to-r from-amber-600 to-amber-700 hover:from-amber-500 hover:to-amber-600 text-stone-950 font-semibold px-5 py-2.5 rounded-full shadow-md shadow-amber-900/20 text-sm transition-all duration-200 transform hover:-translate-y-0.5 active:translate-y-0"
          >
            <span>Solicitar propuesta</span>
            <ArrowRight className="w-4 h-4 text-stone-950" />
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
          <div className="pt-4 border-t border-stone-800/80 flex flex-col gap-3">
            <a
              href="#contacto"
              onClick={() => setMobileMenuOpen(false)}
              className="w-full text-center bg-amber-600 hover:bg-amber-500 text-stone-950 font-semibold px-5 py-3 rounded-xl shadow-md transition-colors"
            >
              Solicitar propuesta y demostración
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
