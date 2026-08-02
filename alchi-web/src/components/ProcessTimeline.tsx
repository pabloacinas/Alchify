"use client";

import React from "react";
import { ClipboardCheck, Cpu, Rocket, Clock, Check, Info } from "lucide-react";

export default function ProcessTimeline() {
  const phases = [
    {
      number: "Fase I",
      title: "Estudio y Configuración Gastronómica",
      description:
        "Analizamos en profundidad tu carta, carta de vinos, horarios de cocina, distribución del plano de mesas y políticas de cancelación o reserva. Configuramos el vocabulario y tono para que representen perfectamente la hospitalidad de tu local.",
      icon: <ClipboardCheck className="w-6 h-6 text-amber-800" />,
    },
    {
      number: "Fase II",
      title: "Desarrollo de Conectores y Pruebas de Voz",
      description:
        "Desarrollamos la conexión personalizada con tu sistema informático preexistente o implantamos tu nueva base de datos nativa. Enlazamos las líneas telefónicas y realizamos llamadas de prueba reales junto al equipo directivo y de sala.",
      icon: <Cpu className="w-6 h-6 text-amber-800" />,
    },
    {
      number: "Fase III",
      title: "Puesta en Marcha y Calibración en Vivo",
      description:
        "Activamos la atención telefónica y la gestión de reservas 24/7 sin interrumpir ni un solo servicio de cenas o comidas. Realizamos una monitorización continua inicial y ajustes finos según la interacción real con tus comensales.",
      icon: <Rocket className="w-6 h-6 text-amber-800" />,
    },
  ];

  return (
    <section className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <span className="text-xs font-bold uppercase tracking-widest text-amber-800 bg-amber-600/10 px-3.5 py-1.5 rounded-full border border-amber-800/20">
            Hoja de Ruta del Proyecto
          </span>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Proceso de implantación <span className="text-amber-800">transparente y seguro</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            Una metodología rigurosa pensada para que tu equipo de sala no tenga que dedicar tiempo técnico ni paralizar su rutina habitual.
          </p>
        </div>

        {/* 3 Phases Timeline Card Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 relative max-w-6xl mx-auto">
          {phases.map((phase, idx) => (
            <div
              key={phase.number}
              className="bg-white rounded-3xl p-8 border border-stone-300 shadow-sm hover:shadow-xl hover:border-amber-700/40 transition-all duration-300 flex flex-col justify-between group relative overflow-hidden"
            >
              <div>
                <div className="flex items-center justify-between pb-5 mb-6 border-b border-stone-100">
                  <div className="w-12 h-12 rounded-2xl bg-[#faf8f5] border border-stone-200 flex items-center justify-center group-hover:bg-amber-50 transition-colors">
                    {phase.icon}
                  </div>
                  <span className="text-xs font-mono uppercase tracking-widest font-extrabold text-stone-400 bg-stone-100 px-3 py-1 rounded-full border border-stone-200 group-hover:text-amber-900 group-hover:bg-amber-100/50 transition-colors">
                    {phase.number}
                  </span>
                </div>

                <h3 className="font-['Outfit'] text-xl font-bold text-stone-900 mb-4 group-hover:text-amber-900 transition-colors">
                  {phase.title}
                </h3>
                
                <p className="text-stone-600 text-sm sm:text-base leading-relaxed">
                  {phase.description}
                </p>
              </div>

              <div className="pt-6 mt-6 border-t border-stone-100 flex items-center gap-2 text-xs text-stone-400">
                <Check className="w-4 h-4 text-emerald-600" />
                <span className="font-semibold text-stone-600">Fase completada y verificada</span>
              </div>
            </div>
          ))}
        </div>

        {/* Mandatory Explicit Honesty Statement Box */}
        <div className="mt-16 max-w-3xl mx-auto bg-white p-6 sm:p-8 rounded-2xl border border-stone-300 shadow-md flex items-center gap-5">
          <div className="w-12 h-12 rounded-2xl bg-amber-600/15 text-amber-800 flex items-center justify-center shrink-0">
            <Info className="w-6 h-6" />
          </div>
          <div>
            <h4 className="font-['Outfit'] font-bold text-stone-900 text-base sm:text-lg">
              Plazos de Ejecución del Proyecto
            </h4>
            <p className="text-stone-700 font-medium text-sm sm:text-base mt-1">
              &ldquo;El tiempo de implantación depende del nivel de personalización y de las integraciones necesarias.&rdquo;
            </p>
          </div>
        </div>

      </div>
    </section>
  );
}
