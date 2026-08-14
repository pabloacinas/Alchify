"use client";

import React from "react";
import { ClipboardList, BookOpen, Cpu, PhoneIncoming } from "lucide-react";

export default function ProcessTimeline() {
  const steps = [
    {
      step: "01",
      icon: <ClipboardList className="w-5 h-5 text-amber-800" />,
      title: "Análisis de sala, turnos e integraciones",
      description: "Estudiamos con el responsable de tu local la distribución de las mesas, el volumen habitual de llamadas, la configuración actual de reservas y la viabilidad técnica en caso de conectar con software preexistente.",
    },
    {
      step: "02",
      icon: <BookOpen className="w-5 h-5 text-amber-800" />,
      title: "Carga de carta, alérgenos y normas",
      description: "Introducimos el contenido verídico de tu carta, vinos, precios, platos adaptados y políticas operativas en el sistema, asegurando que el asistente Alchi conozca con exactitud la oferta gastronómica y normas de tu establecimiento.",
    },
    {
      step: "03",
      icon: <Cpu className="w-5 h-5 text-amber-800" />,
      title: "Ajuste de vocabulario y pruebas de diálogo",
      description: "Calibramos el tono, el saludo y la pronunciación del asistente para que respete el estilo de tu local. Realizamos llamadas de prueba para validar que las respuestas sean fluidas y exactas antes de conectarlo en vivo.",
    },
    {
      step: "04",
      icon: <PhoneIncoming className="w-5 h-5 text-amber-800" />,
      title: "Conexión en línea y atención activa",
      description: "Activamos el asistente en la línea telefónica de reservas. Tu local pasa a disponer de cobertura ininterrumpida las 24 horas para recibir llamadas de comensales en cualquier franja y sin líneas comunicando.",
    },
  ];

  return (
    <section className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header (No kicker above title) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Cómo implantamos <span className="font-['Outfit'] font-bold">Alchi<span className="text-amber-500">fy</span></span> en <span className="text-amber-500">tu restaurante</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            Un proceso riguroso para asegurar que el sistema comprende cada detalle operativo de tu comedor antes de responder a la primera llamada real.
          </p>

          {/* Mandatory honesty rule on implementation timelines */}
          <div className="pt-2">
            <div className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-stone-100 border border-stone-300 text-stone-800 text-sm font-semibold">
              <span>&ldquo;El tiempo de implantación depende del nivel de personalización y de las integraciones necesarias.&rdquo;</span>
            </div>
          </div>
        </div>

        {/* Timeline Grid (Without repetitive fake verification checkmarks) */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8 max-w-7xl mx-auto relative">
          
          {steps.map((item) => (
            <div
              key={item.step}
              className="bg-white rounded-2xl p-7 border border-stone-300 shadow-sm flex flex-col justify-between relative z-10"
            >
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div className="w-10 h-10 rounded-xl bg-stone-100 border border-stone-200 flex items-center justify-center">
                    {item.icon}
                  </div>
                  <span className="font-['Outfit'] font-bold text-xl text-stone-300">
                    Fase {item.step}
                  </span>
                </div>

                <h3 className="font-['Outfit'] font-bold text-lg text-stone-900 leading-snug">
                  {item.title}
                </h3>

                <p className="text-stone-600 text-sm sm:text-base leading-relaxed font-normal">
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
