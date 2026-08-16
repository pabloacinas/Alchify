"use client";

import React from "react";
import { PhoneCall, CalendarCheck, MessageSquare } from "lucide-react";

export default function HowItWorks() {
  const steps = [
    {
      icon: <PhoneCall className="w-5 h-5" />,
      title: "El cliente llama",
      description: "Alchi responde al instante con voz natural.",
    },
    {
      icon: <CalendarCheck className="w-5 h-5" />,
      title: "Alchi busca mesa",
      description: "Consulta disponibilidad y asigna mesa en tiempo real.",
    },
    {
      icon: <MessageSquare className="w-5 h-5" />,
      title: "Confirmación al móvil",
      description: "El comensal recibe su reserva por WhatsApp o SMS.",
    },
  ];

  return (
    <section
      id="como-funciona"
      className="py-24 sm:py-32 bg-[#121216] text-stone-100 border-b border-stone-800/80 relative overflow-hidden"
    >
      {/* Ambient glow */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-amber-600/8 rounded-full blur-[140px] pointer-events-none" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">

        {/* Header */}
        <div className="text-center max-w-3xl mx-auto mb-20">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-100 leading-tight">
            Así funciona una reserva con{" "}
            <span className="text-amber-500">Alchify</span>
          </h2>
        </div>

        {/* Steps — horizontal flow with connecting line */}
        <div className="max-w-5xl mx-auto relative">
          {/* Connecting line (desktop only) */}
          <div className="hidden md:block absolute top-10 left-[calc(16.66%+20px)] right-[calc(16.66%+20px)] h-px bg-gradient-to-r from-amber-500/60 via-amber-500/30 to-amber-500/60" />

          <div className="grid grid-cols-1 md:grid-cols-3 gap-12 md:gap-8">
            {steps.map((step) => (
              <div key={step.title} className="text-center space-y-5">
                {/* Icon circle */}
                <div className="mx-auto w-20 h-20 rounded-full bg-amber-500/10 border border-amber-500/25 flex items-center justify-center text-amber-400 relative">
                  {step.icon}
                </div>

                <h3 className="font-['Outfit'] text-xl font-bold text-stone-100">
                  {step.title}
                </h3>

                <p className="text-stone-400 text-sm leading-relaxed max-w-xs mx-auto">
                  {step.description}
                </p>
              </div>
            ))}
          </div>
        </div>

      </div>
    </section>
  );
}
