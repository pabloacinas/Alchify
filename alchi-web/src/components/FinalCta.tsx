"use client";

import React from "react";
import { PhoneCall, ArrowRight, ShieldCheck, Heart } from "lucide-react";

export default function FinalCta() {
  return (
    <footer className="w-full bg-[#0c0c0e] text-stone-100 relative overflow-hidden">
      {/* Background illumination */}
      <div className="absolute top-1/2 right-1/4 w-[600px] h-[600px] bg-amber-600/15 rounded-full blur-[160px] pointer-events-none -translate-y-1/2" />

      {/* Main Closing Call to Action Banner */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-24 pb-20 border-b border-stone-800/90 relative z-10 text-center">
        <div className="max-w-4xl mx-auto space-y-8">
          
          <div className="w-16 h-16 rounded-3xl bg-gradient-to-br from-amber-600 to-amber-800 flex items-center justify-center shadow-xl shadow-amber-900/40 mx-auto transform hover:scale-105 transition-transform">
            <PhoneCall className="w-8 h-8 text-stone-100 animate-pulse" />
          </div>

          <blockquote className="font-['Outfit'] text-3xl sm:text-5xl lg:text-[54px] font-bold text-stone-100 tracking-tight leading-[1.12] max-w-3xl mx-auto">
            &ldquo;Tu teléfono volverá a sonar durante el próximo servicio. <span className="text-transparent bg-clip-text bg-gradient-to-r from-amber-400 via-amber-200 to-amber-500">Deja que Alchi atienda las llamadas</span> mientras tu equipo se concentra en la sala y la cocina.&rdquo;
          </blockquote>

          <div className="pt-4 flex flex-col sm:flex-row items-center justify-center gap-4">
            <a
              href="#contacto"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-3 bg-gradient-to-r from-amber-500 via-amber-600 to-amber-700 hover:from-amber-400 hover:via-amber-500 hover:to-amber-600 text-stone-950 font-extrabold px-9 py-4 rounded-full shadow-2xl shadow-amber-900/40 text-base transition-all duration-200 transform hover:-translate-y-0.5"
            >
              <span>Solicitar demostración y propuesta hoy</span>
              <ArrowRight className="w-5 h-5 text-stone-950" />
            </a>

            <a
              href="#demostracion"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 bg-stone-900/80 hover:bg-stone-800 text-stone-300 font-semibold px-6 py-4 rounded-full border border-stone-800 hover:border-amber-500/40 text-sm transition-colors"
            >
              Volver a escuchar demostración real
            </a>
          </div>

        </div>
      </div>

      {/* Footer Navigation & Copyright Bar */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 relative z-10">
        <div className="flex flex-col md:flex-row items-center justify-between gap-6 text-xs text-stone-400">
          
          {/* Brand Info */}
          <div className="flex items-center gap-3">
            <span className="font-['Outfit'] font-extrabold text-stone-200 text-lg tracking-tight">Alchi</span>
            <span className="text-stone-600">|</span>
            <span>Inteligencia de Recepción y Reservas para Hostelería</span>
          </div>

          {/* Nav Links */}
          <div className="flex flex-wrap justify-center gap-6 text-stone-400 font-medium">
            <a href="#problema" className="hover:text-amber-400 transition-colors">El Problema</a>
            <a href="#funcionalidades" className="hover:text-amber-400 transition-colors">Funcionalidades</a>
            <a href="#demostracion" className="hover:text-amber-400 transition-colors">Demo Interactiva</a>
            <a href="#personalizacion" className="hover:text-amber-400 transition-colors">Adaptabilidad</a>
            <a href="#integraciones" className="hover:text-amber-400 transition-colors">Integraciones</a>
            <a href="#faq" className="hover:text-amber-400 transition-colors">Preguntas Frecuentes</a>
          </div>

          {/* Copyright */}
          <div className="flex items-center gap-1.5 text-stone-500">
            <span>© 2026 Alchi. Todos los derechos reservados.</span>
          </div>

        </div>
      </div>
    </footer>
  );
}
