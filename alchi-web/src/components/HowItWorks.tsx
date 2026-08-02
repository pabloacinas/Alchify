"use client";

import React from "react";
import { PhoneCall, CalendarCheck, MessageSquare } from "lucide-react";

export default function HowItWorks() {
  const steps = [
    {
      number: "01",
      icon: <PhoneCall className="w-6 h-6 text-amber-800" />,
      title: "El comensal llama por teléfono",
      description:
        "El cliente marca al número habitual de tu restaurante. Alchi responde al instante dialogando con voz humana y comprensiva, identificando de manera fluida expresiones cotidianas, pausas e interrupciones sin requerir locuciones automáticas ni menús numéricos en el teclado.",
    },
    {
      number: "02",
      icon: <CalendarCheck className="w-6 h-6 text-amber-800" />,
      title: "Alchi informa de la carta y busca mesa",
      description:
        "Si el comensal pregunta por vuestros horarios, terraza, opciones vegetarianas o alérgenos, Alchi le informa con exactitud basándose en la realidad de tu local. En milisegundos consulta tu base de datos nativa; si la hora elegida está llena, ofrece activamente los horarios alternativos que tengas disponibles en ese turno.",
    },
    {
      number: "03",
      icon: <MessageSquare className="w-6 h-6 text-amber-800" />,
      title: "Confirmación en el móvil por WhatsApp o SMS",
      description:
        "Al finalizar el diálogo por teléfono, Alchi registra la mesa en tu sistema y manda el resumen con la confirmación de la reserva directamente al WhatsApp o SMS del cliente. Desde ese mismo mensaje el comensal puede confirmar o cancelar las solicitudes pendientes sin requerir atención manual de los camareros.",
    },
  ];

  return (
    <section id="como-funciona" className="py-24 sm:py-32 bg-[#f3efe8] text-[#1c1b18] border-b border-stone-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Cómo funciona el recorrido de reserva en <span className="text-amber-800">tres pasos sencillos</span>
          </h2>
          <p className="text-stone-700 text-base sm:text-lg leading-relaxed pt-2">
            Una experiencia tan cercana y natural para el comensal como hablar con el encargado del local, gestionada por completo en segundo plano.
          </p>
        </div>

        {/* Steps Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 max-w-6xl mx-auto">
          {steps.map((step) => (
            <div
              key={step.number}
              className="bg-white rounded-2xl p-8 border border-stone-300 shadow-sm flex flex-col justify-between"
            >
              <div className="space-y-5">
                <div className="flex items-center justify-between">
                  <div className="w-12 h-12 rounded-xl bg-[#faf8f5] border border-stone-200 flex items-center justify-center">
                    {step.icon}
                  </div>
                  <span className="font-['Outfit'] font-extrabold text-2xl text-stone-300">
                    {step.number}
                  </span>
                </div>

                <h3 className="font-['Outfit'] text-xl font-bold text-stone-900">
                  {step.title}
                </h3>

                <p className="text-stone-600 text-sm sm:text-base leading-relaxed font-normal">
                  {step.description}
                </p>
              </div>
            </div>
          ))}
        </div>

      </div>
    </section>
  );
}
