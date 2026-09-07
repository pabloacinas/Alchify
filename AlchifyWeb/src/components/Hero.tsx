"use client";

import React from "react";
import { ArrowRight, Volume2, CheckCircle2 } from "lucide-react";

export default function Hero() {
  return (
    <section className="relative w-full bg-[#ff5a1f] text-[#11100f] overflow-hidden border-b-2 border-[#11100f]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid lg:grid-cols-[1fr_340px] min-h-[calc(100svh-72px)]">
          <div className="py-16 sm:py-24 lg:py-28 lg:pr-16 flex flex-col justify-between border-black/25 lg:border-r-2">
            <span className="alchify-rule-label w-fit mb-14">Asistencia telefónica inteligente</span>
            <div>
              <h1 className="hero-fade-in-1 font-['Outfit'] text-[clamp(3.4rem,8vw,7.8rem)] font-extrabold tracking-[-0.07em] leading-[0.82] max-w-5xl">
                Tu restaurante <span className="block text-white">nunca vuelve a perder</span> una reserva al teléfono.
              </h1>
              <p className="hero-fade-in-2 text-base sm:text-xl leading-relaxed max-w-2xl font-semibold mt-9 border-l-2 border-[#11100f] pl-5">
                Atención telefónica 24/7 con conversación natural, gestión al momento en tu libro de reservas digital y confirmación instantánea por WhatsApp.
              </p>
              <div className="hero-fade-in-3 flex flex-col sm:flex-row gap-3 mt-9">
                <a href="#contacto" className="inline-flex items-center justify-center gap-3 bg-[#11100f] text-white font-extrabold px-8 py-4 border-2 border-[#11100f] hover:bg-white hover:text-[#11100f] transition-colors group">
                  <span>Solicitar propuesta</span>
                  <ArrowRight className="w-5 h-5 transition-transform group-hover:translate-x-1" />
                </a>
                <a href="#demostracion" className="inline-flex items-center justify-center gap-2.5 bg-transparent font-bold px-7 py-4 border-2 border-[#11100f] hover:bg-white transition-colors">
                  <Volume2 className="w-5 h-5" />
                  <span>Escuchar llamada real</span>
                </a>
              </div>
            </div>
          </div>

          <aside className="bg-[#11100f] text-white p-7 sm:p-9 flex lg:flex-col justify-between gap-8 border-t-2 lg:border-t-0 border-[#11100f]">
            <div className="text-xs font-bold uppercase tracking-[0.14em] text-white/60">Operativa continua</div>
            <div className="space-y-7">
              <div className="border-t border-white/30 pt-4">
                <div className="font-['Outfit'] text-5xl font-extrabold text-[#ff5a1f]">24/7</div>
                <div className="text-sm text-white/70 mt-1">Atención sin pausas</div>
              </div>
              <div className="border-t border-white/30 pt-4">
                <div className="font-['Outfit'] text-5xl font-extrabold">27</div>
                <div className="flex items-center gap-2 text-sm text-white/70 mt-1"><CheckCircle2 className="w-4 h-4 text-[#ff5a1f]" /> voces masculinas y femeninas</div>
              </div>
              <div className="border-t border-white/30 pt-4">
                <div className="font-['Outfit'] text-2xl font-bold">Sin cortar cocina</div>
                <div className="flex items-center gap-2 text-sm text-white/70 mt-1"><CheckCircle2 className="w-4 h-4 text-[#ff5a1f]" /> Integración operativa</div>
              </div>
            </div>
          </aside>
        </div>
      </div>
    </section>
  );
}
