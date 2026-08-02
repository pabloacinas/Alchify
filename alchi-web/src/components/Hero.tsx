"use client";

import React from "react";
import { Phone, MessageSquare, CalendarCheck2, ArrowRight, ShieldCheck, Volume2, Users, Utensils } from "lucide-react";

export default function Hero() {
  return (
    <section className="relative w-full bg-[#0c0c0e] text-stone-100 overflow-hidden pt-12 pb-24 sm:pt-20 sm:pb-32 border-b border-amber-500/10">
      {/* Ambient warm hospitality lighting glow */}
      <div className="absolute -top-40 -left-40 w-96 h-96 bg-amber-600/10 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute top-1/3 -right-20 w-[500px] h-[500px] bg-amber-800/10 rounded-full blur-[140px] pointer-events-none" />
      
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">
          
          {/* Left Column: Messaging & CTAs */}
          <div className="lg:col-span-7 space-y-8 text-center lg:text-left">
            
            {/* Hospitality Status Tag */}
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-stone-900/90 border border-amber-500/25 text-amber-400 text-xs sm:text-sm font-medium shadow-inner">
              <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse" />
              <span>Recepción digital y atención telefónica 24/7 para hostelería</span>
            </div>

            {/* Main Headline */}
            <h1 className="font-['Outfit'] text-4xl sm:text-6xl xl:text-[64px] font-bold text-stone-100 tracking-tight leading-[1.08] max-w-2xl mx-auto lg:mx-0">
              Tu restaurante <span className="text-transparent bg-clip-text bg-gradient-to-r from-amber-400 via-amber-200 to-amber-500">nunca vuelve a perder</span> una llamada ni una reserva.
            </h1>

            {/* Subtitle */}
            <p className="text-stone-300 text-lg sm:text-xl leading-relaxed max-w-xl mx-auto lg:mx-0 font-normal">
              Atención telefónica 24/7 con conversación natural humana, gestión instantánea en base de datos propia y confirmaciones automáticas por WhatsApp y SMS.
            </p>

            {/* CTAs */}
            <div className="flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-4 pt-2">
              <a
                href="#contacto"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-3 bg-gradient-to-r from-amber-500 via-amber-600 to-amber-700 hover:from-amber-400 hover:via-amber-500 hover:to-amber-600 text-stone-950 font-bold px-8 py-4 rounded-full shadow-xl shadow-amber-900/30 text-base transition-all duration-200 transform hover:-translate-y-0.5 active:translate-y-0"
              >
                <span>Solicitar propuesta y demostración</span>
                <ArrowRight className="w-5 h-5 text-stone-950" />
              </a>

              <a
                href="#demostracion"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-3 bg-stone-900/80 hover:bg-stone-800/90 text-stone-200 hover:text-amber-300 font-semibold px-6 py-4 rounded-full border border-stone-700/80 hover:border-amber-500/40 text-base transition-all duration-200 shadow-md"
              >
                <Volume2 className="w-5 h-5 text-amber-500 animate-pulse" />
                <span>Escuchar demostración real</span>
              </a>
            </div>

            {/* Trust Badges */}
            <div className="pt-6 border-t border-stone-800/80 flex flex-wrap items-center justify-center lg:justify-start gap-y-3 gap-x-8 text-xs text-stone-400 font-medium">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-amber-500" />
                <span>Base de datos propia en tiempo real</span>
              </div>
              <div className="flex items-center gap-2">
                <Utensils className="w-4 h-4 text-amber-500" />
                <span>Adaptable desde Tratto hasta Fine Dining</span>
              </div>
            </div>

          </div>

          {/* Right Column: Live FOH Hostess Stand Simulation */}
          <div className="lg:col-span-5 relative">
            
            {/* Main FOH Dashboard Mockup Card */}
            <div className="relative z-10 bg-gradient-to-b from-[#16161c] to-[#111116] rounded-2xl border border-stone-700/70 p-6 shadow-2xl shadow-black/80 space-y-5 animate-float-card">
              
              {/* Header: Call Active Status */}
              <div className="flex items-center justify-between pb-4 border-b border-stone-800/90">
                <div className="flex items-center gap-3">
                  <div className="w-3 h-3 rounded-full bg-emerald-500 animate-pulse ring-4 ring-emerald-500/20" />
                  <span className="text-xs uppercase tracking-wider font-bold text-stone-300">
                    Llamada Activa · Línea Principal
                  </span>
                </div>
                <span className="font-mono text-xs text-amber-400 font-medium bg-amber-500/10 px-2.5 py-1 rounded border border-amber-500/20">
                  Voz Natural IA
                </span>
              </div>

              {/* Acoustic Waveform Simulation */}
              <div className="bg-stone-950/90 rounded-xl p-4 border border-stone-800 space-y-3">
                <div className="flex items-center justify-between text-xs text-stone-400">
                  <span>Comensal entrante (Madrid)</span>
                  <span className="font-mono text-stone-300">01:14</span>
                </div>

                {/* Animated Voice Bars */}
                <div className="h-12 flex items-center justify-between gap-1.5 px-2">
                  {[...Array(20)].map((_, i) => (
                    <span
                      key={i}
                      className={`w-1.5 bg-gradient-to-t from-amber-700 via-amber-500 to-amber-300 rounded-full transition-all duration-300 animate-waveform-${(i % 6) + 1}`}
                      style={{ height: `${Math.max(20, (Math.sin(i) * 50 + 50))}%` }}
                    />
                  ))}
                </div>

                {/* Live Transcript Snippet */}
                <div className="text-xs text-stone-300 italic bg-stone-900/60 p-2.5 rounded border border-stone-800/80 font-mono">
                  <span className="text-amber-400 font-semibold not-italic">Alchi: </span>
                  &ldquo;¡Buenas tardes! Sí, tenemos disponibilidad en el salón principal para 4 personas este viernes a las 21:30...&rdquo;
                </div>
              </div>

              {/* Database Realtime Action */}
              <div className="grid grid-cols-2 gap-3 pt-1">
                <div className="bg-[#1b1b22] p-3 rounded-xl border border-amber-500/20 shadow-sm flex flex-col justify-between">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-amber-400">Asignación</span>
                    <Users className="w-4 h-4 text-amber-400" />
                  </div>
                  <p className="text-sm font-bold text-stone-100">Mesa 4 · Salón Sur</p>
                  <p className="text-xs text-stone-400 mt-0.5">Viernes 21:30h · 4 pax</p>
                </div>

                <div className="bg-[#1b1b22] p-3 rounded-xl border border-stone-700/60 shadow-sm flex flex-col justify-between">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">Estado</span>
                    <CalendarCheck2 className="w-4 h-4 text-emerald-400" />
                  </div>
                  <p className="text-sm font-bold text-emerald-300">Reserva Confirmada</p>
                  <p className="text-xs text-stone-400 mt-0.5">Sin solapamientos</p>
                </div>
              </div>

              {/* WhatsApp Confirmation preview card */}
              <div className="bg-gradient-to-r from-emerald-950/50 to-[#14231b] p-3.5 rounded-xl border border-emerald-500/30 flex items-start gap-3 shadow-inner">
                <div className="w-8 h-8 rounded-full bg-emerald-600 flex items-center justify-center shrink-0 shadow">
                  <MessageSquare className="w-4 h-4 text-white fill-current" />
                </div>
                <div className="text-xs space-y-1 text-stone-200">
                  <div className="flex items-center justify-between font-semibold">
                    <span className="text-emerald-400">WhatsApp Automático</span>
                    <span className="text-[10px] text-stone-400">Justo ahora</span>
                  </div>
                  <p className="text-stone-300 leading-snug">
                    <strong className="text-white">Alchi Burger & Bar:</strong> Hola Javier, tu mesa para <span className="text-amber-300 font-semibold">4 comensales</span> el <span className="text-amber-300 font-semibold">viernes a las 21:30</span> ha sido registrada y confirmada. ¡Os esperamos!
                  </p>
                </div>
              </div>

            </div>

            {/* Decorative background glow under card */}
            <div className="absolute -bottom-6 -right-6 w-full h-full bg-amber-600/10 rounded-3xl -z-10 blur-xl pointer-events-none" />
          </div>

        </div>
      </div>
    </section>
  );
}
