"use client";

import React from "react";
import { Mic, BookOpen, Clock, MessageSquare, Sliders, LayoutGrid } from "lucide-react";

export default function FeaturesGrid() {
  const features = [
    {
      icon: <Mic className="w-5 h-5 text-amber-700" />,
      title: "Conversación fluida",
      description: "Entiende cambios a mitad de frase sin menús numéricos.",
    },
    {
      icon: <BookOpen className="w-5 h-5 text-amber-700" />,
      title: "Dudas sobre tu carta",
      description: "Horarios, alérgenos, terraza, precios — todo de tu local.",
    },
    {
      icon: <LayoutGrid className="w-5 h-5 text-amber-700" />,
      title: "Asignación inteligente de mesas",
      description: "Combina mesas colindantes según tu plano de sala.",
    },
    {
      icon: <Clock className="w-5 h-5 text-amber-700" />,
      title: "Alternativas si no hay hueco",
      description: "Ofrece los turnos libres más cercanos a la hora pedida.",
    },
    {
      icon: <MessageSquare className="w-5 h-5 text-amber-700" />,
      title: "WhatsApp y SMS",
      description: "Confirmación al móvil; cancelación desde el mismo chat.",
    },
    {
      icon: <Sliders className="w-5 h-5 text-amber-700" />,
      title: "Tus normas de sala",
      description: "Tiempo en mesa, horarios límite y reglas de tu negocio.",
    },
  ];

  return (
    <section id="funcionalidades" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">

        {/* Header */}
        <div className="text-center max-w-3xl mx-auto mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Qué más puede hacer Alchi{" "}
            <span className="text-amber-500">por tu restaurante</span>
          </h2>
        </div>

        {/* Feature list — compact rows, not heavy cards */}
        <div className="max-w-4xl mx-auto grid grid-cols-1 sm:grid-cols-2 gap-x-12 gap-y-10">
          {features.map((item, index) => (
            <div key={index} className="flex items-start gap-4">
              <div className="w-10 h-10 rounded-lg bg-amber-50 border border-amber-200/80 flex items-center justify-center shrink-0 mt-0.5">
                {item.icon}
              </div>
              <div>
                <h3 className="font-['Outfit'] font-bold text-base text-stone-900 mb-1">
                  {item.title}
                </h3>
                <p className="text-stone-500 text-sm leading-relaxed">
                  {item.description}
                </p>
              </div>
            </div>
          ))}
        </div>

      </div>
    </section>
  );
}
