"use client";

import React from "react";
import { ArrowRight, Volume2, CheckCircle2 } from "lucide-react";

export default function Hero() {
  return (
    <section className="alchify-hero relative w-full bg-[#ff5a1f] text-[#11100f] overflow-hidden border-b-2 border-[#11100f]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid lg:grid-cols-[1fr_340px] lg:min-h-[calc(100svh-72px)]">
          <div className="py-14 sm:py-20 lg:py-28 lg:pr-16 border-black/25 lg:border-r-2">
            <div className="flex items-center gap-4 mb-9 sm:mb-11 lg:mb-12" aria-label="Asistencia telefónica inteligente">
              <span className="shrink-0 text-[11px] sm:text-xs font-extrabold uppercase tracking-[0.14em] leading-none">
                Asistencia telefónica inteligente
              </span>
              <span className="h-px flex-1 bg-[#11100f]/70" aria-hidden="true" />
            </div>

            <div>
              <h1 className="hero-fade-in-1 font-['Outfit'] text-[clamp(3rem,13vw,5.5rem)] sm:text-[clamp(4rem,9vw,7.8rem)] font-extrabold tracking-[-0.065em] leading-[0.86] max-w-5xl">
                <span className="block">Tu restaurante</span>
                <span className="block text-white">nunca vuelve a perder</span>
                <span className="block">una reserva</span>
                <span className="block">al teléfono.</span>
              </h1>

              <p className="hero-fade-in-2 text-[15px] sm:text-xl leading-[1.5] max-w-xl font-semibold mt-8 sm:mt-9 border-l-2 border-[#11100f] pl-4 sm:pl-5">
                Atención telefónica 24/7 con conversación natural, gestión al momento en tu libro de reservas digital y confirmación instantánea por WhatsApp.
              </p>

              <div className="hero-fade-in-3 flex flex-col sm:flex-row gap-3 mt-8 sm:mt-9">
                <a
                  href="#contacto"
                  className="inline-flex items-center justify-between sm:justify-center gap-3 bg-[#11100f] text-white font-extrabold px-7 py-4 border-2 border-[#11100f] hover:bg-white hover:text-[#11100f] transition-colors group"
                >
                  <span>Solicitar propuesta</span>
                  <ArrowRight className="w-5 h-5 transition-transform group-hover:translate-x-1" />
                </a>

                <a
                  href="#demostracion"
                  className="inline-flex items-center justify-center gap-2.5 bg-transparent font-bold px-5 py-3 sm:px-7 sm:py-4 border-2 border-[#11100f] hover:bg-white transition-colors"
                >
                  <Volume2 className="w-5 h-5" />
                  <span>Escuchar llamada real</span>
                </a>
              </div>
            </div>
          </div>

          <aside className="bg-[#11100f] text-white -mx-4 sm:-mx-6 lg:mx-0 p-6 sm:p-8 lg:p-9 border-t-2 lg:border-t-0 border-[#11100f]">
            <div className="grid grid-cols-2 gap-x-6 gap-y-6 lg:flex lg:h-full lg:flex-col lg:justify-between lg:gap-8">
              <div className="col-span-2 text-xs font-bold uppercase tracking-[0.14em] text-white/60">
                Operativa continua
              </div>

              <div className="border-t border-white/30 pt-4">
                <div className="font-['Outfit'] text-4xl sm:text-5xl font-extrabold text-[#ff5a1f]">24/7</div>
                <div className="text-sm text-white/70 mt-1">Atención sin pausas</div>
              </div>

              <div className="border-t border-white/30 pt-4">
                <div className="font-['Outfit'] text-4xl sm:text-5xl font-extrabold">27</div>
                <div className="flex items-start gap-2 text-sm text-white/70 mt-1">
                  <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0 text-[#ff5a1f]" />
                  <span>voces masculinas y femeninas</span>
                </div>
              </div>

              <div className="col-span-2 border-t border-white/30 pt-4 lg:col-span-1">
                <div className="font-['Outfit'] text-2xl sm:text-3xl font-bold">Sin cortar cocina</div>
                <div className="flex items-center gap-2 text-sm text-white/70 mt-1">
                  <CheckCircle2 className="w-4 h-4 shrink-0 text-[#ff5a1f]" />
                  <span>Integración operativa</span>
                </div>
              </div>
            </div>
          </aside>
        </div>
      </div>
    </section>
  );
}
