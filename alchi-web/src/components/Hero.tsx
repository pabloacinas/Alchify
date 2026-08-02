"use client";

import React from "react";
import { ArrowRight, MessageSquare, Volume2 } from "lucide-react";

export default function Hero() {
  return (
    <section className="relative w-full bg-[#0c0c0e] text-stone-100 overflow-hidden pt-12 pb-24 sm:pt-20 sm:pb-28 border-b border-stone-800/80">
      {/* Subtle background glow */}
      <div className="absolute -top-32 left-1/4 w-[500px] h-[500px] bg-amber-600/10 rounded-full blur-[140px] pointer-events-none" />
      
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-10 items-center">
          
          {/* Left Column: Direct value proposition */}
          <div className="lg:col-span-6 space-y-8 text-center lg:text-left">
            
            <h1 className="font-['Outfit'] text-4xl sm:text-6xl xl:text-[64px] font-bold text-stone-100 tracking-tight leading-[1.08]">
              Tu restaurante <span className="text-amber-500">nunca vuelve a perder</span> una reserva al teléfono.
            </h1>

            <p className="text-stone-300 text-lg sm:text-xl leading-relaxed max-w-lg mx-auto lg:mx-0 font-normal">
              Atención telefónica 24/7 con conversación natural, gestión al momento en base de datos propia y confirmación por WhatsApp o SMS.
            </p>

            <div className="flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-4 pt-2">
              <a
                href="#contacto"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-3 bg-amber-500 hover:bg-amber-400 text-stone-950 font-bold px-8 py-4 rounded-full shadow-lg text-base transition-colors duration-200"
              >
                <span>Solicitar propuesta</span>
                <ArrowRight className="w-5 h-5 text-stone-950" />
              </a>

              <a
                href="#demostracion"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 text-stone-400 hover:text-stone-200 font-semibold px-5 py-4 transition-colors text-base"
              >
                <Volume2 className="w-5 h-5 text-amber-500" />
                <span>Escuchar llamada real</span>
              </a>
            </div>
          </div>

          {/* Right Column: Distilled conversational simulation (No nested cards!) */}
          <div className="lg:col-span-6 relative">
            <div className="bg-[#141418] rounded-3xl border border-stone-800/90 p-6 sm:p-8 shadow-2xl space-y-6">
              
              {/* Call Status Header */}
              <div className="flex items-center justify-between border-b border-stone-800 pb-4">
                <div className="flex items-center gap-2.5">
                  <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                  <span className="text-xs uppercase tracking-wider font-bold text-stone-300">
                    Línea en curso · Salón Principal
                  </span>
                </div>
                <span className="font-mono text-xs text-stone-500">21:30h</span>
              </div>

              {/* Minimalist acoustic stream and dialogue */}
              <div className="space-y-4">
                <div className="flex items-center gap-1">
                  {[...Array(28)].map((_, i) => (
                    <span
                      key={i}
                      className="w-1 bg-amber-500/80 rounded-full transition-all duration-300 animate-waveform"
                      style={{ height: `${Math.max(8, Math.sin(i * 0.4) * 20 + 16)}px` }}
                    />
                  ))}
                </div>

                <div className="space-y-3 text-sm leading-relaxed pt-1">
                  <p className="text-stone-400">
                    <strong className="text-stone-200 block text-xs uppercase tracking-wider font-bold">Cliente</strong>
                    &ldquo;Hola, quería saber si tenéis mesa para cenar este viernes cuatro personas.&rdquo;
                  </p>
                  <p className="text-amber-100 bg-amber-950/20 border-l-2 border-amber-500 pl-3 py-1">
                    <strong className="text-amber-500 block text-xs uppercase tracking-wider font-bold">Alchi</strong>
                    &ldquo;Buenas tardes. Sí, tenemos disponibilidad en el salón principal para el viernes a las 21:30. ¿A qué nombre anoto la mesa?&rdquo;
                  </p>
                </div>
              </div>

              {/* Single merged result status row */}
              <div className="pt-3 border-t border-stone-800/80 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs">
                <div className="text-stone-300">
                  <span className="text-stone-500 block">Estado en libro digital</span>
                  <strong className="text-stone-100">Mesa 4 asignada y verificada</strong>
                </div>
                
                <div className="flex items-center gap-2 bg-emerald-950/40 text-emerald-400 border border-emerald-800/50 px-3 py-2 rounded-full font-medium">
                  <MessageSquare className="w-3.5 h-3.5" />
                  <span>Confirmación WhatsApp enviada</span>
                </div>
              </div>

            </div>
          </div>

        </div>
      </div>
    </section>
  );
}
