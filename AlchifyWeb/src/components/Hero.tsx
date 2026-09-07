"use client";

import React from "react";
import { ArrowRight, Play, PhoneCall, MessageCircle, PanelsTopLeft } from "lucide-react";

const channels = [
  { icon: PhoneCall, number: "01", title: "Llamadas", detail: "Conversaciones naturales y reservas" },
  { icon: PanelsTopLeft, number: "02", title: "Alchify App", detail: "Agenda, mesas y control de sala" },
  { icon: MessageCircle, number: "03", title: "WhatsApp IA", detail: "Consultas y gestión por chat" },
];

export default function Hero() {
  return (
    <section className="alchify-hero w-full overflow-hidden border-b-2 border-[#11100f] bg-[#ff5a1f] text-[#11100f]">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid lg:min-h-[calc(100svh-72px)] lg:grid-cols-[minmax(0,1fr)_360px]">
          <div className="border-black/25 py-14 sm:py-20 lg:border-r-2 lg:py-24 lg:pr-16">
            <div className="mb-9 flex items-center gap-4 sm:mb-11">
              <span className="shrink-0 text-[11px] font-extrabold uppercase tracking-[0.16em] sm:text-xs">Sistema de reservas para restaurantes</span>
              <span className="h-px flex-1 bg-[#11100f]/70" aria-hidden="true" />
            </div>

            <h1 className="hero-fade-in-1 max-w-5xl font-['Outfit'] text-[clamp(3.3rem,13vw,6rem)] font-extrabold leading-[0.84] tracking-[-0.065em] sm:text-[clamp(5rem,9vw,8rem)]">
              <span className="block">Tu restaurante</span>
              <span className="block text-white">nunca vuelve a perder</span>
              <span className="block">una reserva</span>
              <span className="block">al teléfono.</span>
            </h1>

            <p className="hero-fade-in-2 mt-8 max-w-2xl border-l-2 border-[#11100f] pl-4 text-[15px] font-semibold leading-[1.5] sm:mt-9 sm:pl-5 sm:text-xl">
              Alchify atiende llamadas, gestiona disponibilidad y centraliza el trabajo de sala. Añade la aplicación completa y el chatbot de WhatsApp según las necesidades de tu restaurante.
            </p>

            <div className="hero-fade-in-3 mt-8 flex flex-col gap-3 sm:mt-9 sm:flex-row">
              <a href="#contacto" className="group inline-flex items-center justify-between gap-3 border-2 border-[#11100f] bg-[#11100f] px-7 py-4 font-extrabold text-white transition-colors hover:bg-white hover:text-[#11100f] sm:justify-center">
                <span>Solicitar propuesta</span>
                <ArrowRight className="h-5 w-5 transition-transform group-hover:translate-x-1" />
              </a>
              <a href="#demostracion" className="inline-flex items-center justify-center gap-2.5 border-2 border-[#11100f] bg-transparent px-5 py-3 font-bold transition-colors hover:bg-white sm:px-7 sm:py-4">
                <Play className="h-5 w-5" />
                <span>Ver Alchify en acción</span>
              </a>
            </div>
          </div>

          <aside className="-mx-4 border-t-2 border-[#11100f] bg-[#11100f] p-6 text-white sm:-mx-6 sm:p-8 lg:mx-0 lg:border-t-0 lg:p-9">
            <div className="flex h-full flex-col">
              <div className="mb-5 text-xs font-bold uppercase tracking-[0.14em] text-white/55">Un sistema · tres canales</div>
              <div className="grid flex-1 sm:grid-cols-3 lg:grid-cols-1">
                {channels.map(({ icon: Icon, number, title, detail }) => (
                  <div key={title} className="grid grid-cols-[42px_1fr] gap-3 border-t border-white/25 py-5 sm:border-l sm:border-t-0 sm:px-5 sm:first:border-l-0 lg:border-l-0 lg:border-t lg:px-0">
                    <span className="font-['Outfit'] text-2xl font-extrabold text-[#ff5a1f]">{number}</span>
                    <div>
                      <div className="flex items-center gap-2 font-['Outfit'] text-xl font-bold"><Icon className="h-4 w-4 text-[#ff5a1f]" /> {title}</div>
                      <p className="mt-1 text-sm leading-snug text-white/60">{detail}</p>
                    </div>
                  </div>
                ))}
              </div>
              <p className="border-t border-white/25 pt-5 text-xs leading-relaxed text-white/50">La configuración final depende del plan y de las integraciones necesarias.</p>
            </div>
          </aside>
        </div>
      </div>
    </section>
  );
}
