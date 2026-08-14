"use client";

import React from "react";
import { ArrowRight, Volume2, CheckCircle2 } from "lucide-react";

export default function Hero() {
  return (
    <section className="relative w-full bg-[#0c0c0e] text-stone-100 overflow-hidden pt-20 pb-28 sm:pt-28 sm:pb-36 border-b border-stone-800/80">
      
      {/* Dynamic breathing background hospitality glow */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[700px] h-[700px] bg-amber-600/10 rounded-full blur-[160px] pointer-events-none animate-glow-breathe" />
      
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        <div className="max-w-4xl mx-auto text-center space-y-8">
          
          {/* Headline */}
          <h1 className="hero-fade-in-1 font-['Outfit'] text-4xl sm:text-6xl lg:text-[72px] font-bold text-stone-100 tracking-tight leading-[1.08] max-w-3xl mx-auto">
            Tu restaurante <span className="text-amber-500 inline-block drop-shadow-[0_0_15px_rgba(245,158,11,0.25)]">nunca vuelve a perder</span> una reserva al teléfono.
          </h1>

          {/* Description */}
          <p className="hero-fade-in-2 text-stone-300 text-lg sm:text-xl sm:leading-relaxed max-w-2xl mx-auto font-normal">
            Atención telefónica 24/7 con conversación natural, gestión al momento en tu libro de reservas digital y confirmación instantánea por WhatsApp.
          </p>

          {/* Call to Actions */}
          <div className="hero-fade-in-3 flex flex-col sm:flex-row items-center justify-center gap-4 pt-2">
            <a
              href="#contacto"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-3 bg-amber-500 hover:bg-amber-400 text-amber-950 font-extrabold px-9 py-4.5 rounded-full shadow-xl shadow-amber-950/40 text-base transition-all duration-200 hover:scale-[1.02] active:scale-95 group"
            >
              <span>Solicitar propuesta</span>
              <ArrowRight className="w-5 h-5 text-amber-950 transition-transform duration-200 group-hover:translate-x-1" />
            </a>

            <a
              href="#demostracion"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 bg-stone-900/90 hover:bg-stone-800 text-stone-200 hover:text-white font-bold px-7 py-4.5 rounded-full border border-stone-700/80 transition-all text-base shadow-md hover:scale-[1.01]"
            >
              <Volume2 className="w-5 h-5 text-amber-400 animate-pulse" />
              <span>Escuchar llamada real</span>
            </a>
          </div>

          {/* Operational sub-badges */}
          <div className="hero-fade-in-3 pt-6 flex flex-col sm:flex-row items-center justify-center gap-4 sm:gap-8 text-xs font-semibold text-stone-400">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
              <span>27 voces masculinas y femeninas</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
              <span>Integración sin cortar cocina</span>
            </div>
          </div>

        </div>
      </div>
    </section>
  );
}
