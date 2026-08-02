"use client";

import React from "react";
import { PhoneOutgoing, Cpu, MessageCircleCheck, ArrowRight } from "lucide-react";

export default function HowItWorks() {
  const steps = [
    {
      number: "01",
      icon: <PhoneOutgoing className="w-7 h-7 text-amber-800" />,
      title: "El comensal llama por teléfono",
      subtitle: "Conversación fluida, adiós al «Pulse 1, Pulse 2»",
      description:
        "El cliente marca al número de teléfono habitual de tu restaurante. Alchi descuelga de forma inmediata y dialoga con voz completamente humana, entendiendo interrupciones, acentos y modismos sin menús robóticos ni locuciones rígidas.",
    },
    {
      number: "02",
      icon: <Cpu className="w-7 h-7 text-amber-800" />,
      title: "Alchi dialoga, consulta carta y mesas",
      subtitle: "Inteligencia lógica al segundo",
      description:
        "Si el cliente pregunta si tenéis terraza, menú sin gluten o el horario de apertura, Alchi le informa al momento. Tras ello, consulta tu base de datos en milisegundos; si el turno deseado está lleno, propone proactivamente horarios alternativos libres.",
    },
    {
      number: "03",
      icon: <MessageCircleCheck className="w-7 h-7 text-amber-800" />,
      title: "Confirmación instantánea por WhatsApp o SMS",
      subtitle: "Sin intervención del camarero",
      description:
        "Una vez acordada la hora y el número de comensales, Alchi asigna la mesa en tu sistema y envía al móvil del cliente una notificación oficial por WhatsApp o SMS, desde donde el usuario puede confirmar o cancelar su solicitud pendiente cómodamente.",
    },
  ];

  return (
    <section className="py-24 sm:py-32 bg-[#f3efe8] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Title */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <span className="text-xs font-bold uppercase tracking-widest text-amber-800 bg-amber-600/10 px-3.5 py-1.5 rounded-full border border-amber-800/20">
            Flujo de Operatoria Natural
          </span>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            De la voz del comensal a una mesa confirmada en <span className="text-amber-800">3 pasos sin fricción</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            Una experiencia tan natural y cordial como hablar con la mejor maitre, respaldada por precisión informática invisible.
          </p>
        </div>

        {/* 3 Steps Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 relative">
          
          {/* Connecting Line (Desktop Only) */}
          <div className="hidden md:block absolute top-24 left-[16%] right-[16%] h-0.5 bg-gradient-to-r from-amber-800/20 via-amber-800/40 to-amber-800/20 z-0" />

          {steps.map((step, idx) => (
            <div
              key={step.number}
              className="relative z-10 bg-white rounded-2xl p-8 border border-stone-300 shadow-md hover:shadow-xl hover:border-amber-700/40 transition-all duration-300 flex flex-col justify-between group"
            >
              <div>
                {/* Step number and icon */}
                <div className="flex items-center justify-between mb-8">
                  <span className="font-['Outfit'] text-4xl font-extrabold text-stone-300 group-hover:text-amber-700 transition-colors">
                    {step.number}
                  </span>
                  <div className="w-14 h-14 rounded-2xl bg-[#faf8f5] border border-stone-200 shadow-sm flex items-center justify-center group-hover:bg-amber-50 transition-colors">
                    {step.icon}
                  </div>
                </div>

                <h3 className="font-['Outfit'] text-xl font-bold text-stone-900 mb-1.5">
                  {step.title}
                </h3>
                <span className="text-xs uppercase tracking-wider text-amber-800 font-bold block mb-4">
                  {step.subtitle}
                </span>

                <p className="text-stone-600 text-sm sm:text-base leading-relaxed">
                  {step.description}
                </p>
              </div>

              <div className="pt-6 mt-6 border-t border-stone-100 flex items-center justify-between text-xs text-stone-400 font-medium">
                <span>Fase 0{idx + 1} del Servicio</span>
                <div className="w-2 h-2 rounded-full bg-amber-600 group-hover:scale-125 transition-transform" />
              </div>
            </div>
          ))}

        </div>

        {/* Bottom Callout */}
        <div className="mt-16 text-center">
          <a
            href="#demostracion"
            className="inline-flex items-center gap-2 text-sm font-bold text-amber-800 hover:text-amber-900 uppercase tracking-wider underline decoration-amber-500 decoration-2 underline-offset-4 transition-all"
          >
            <span>Ver cómo suena este flujo en directo</span>
            <ArrowRight className="w-4 h-4" />
          </a>
        </div>

      </div>
    </section>
  );
}
