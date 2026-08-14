"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, PhoneMissed, Clock } from "lucide-react";

export default function ProblemSection() {
  return (
    <section id="problema" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header (No eyebrow kicker per design rules) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Cuando el teléfono suena en pleno turno de cenas, <span className="text-amber-500">alguien siempre pierde.</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            La atención telefónica manual genera fricción constante durante las horas de mayor actividad: obligar al equipo a abandonar el servicio en la sala deteriora la atención al cliente, pero no descuelgar el teléfono supone perder reservas reales.
          </p>
        </div>

        {/* Comparison Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 sm:gap-12 items-stretch max-w-5xl mx-auto">
          
          {/* Left Column: Traditional Reception */}
          <div className="bg-stone-100/80 rounded-2xl p-8 sm:p-10 border border-stone-300 flex flex-col justify-between">
            <div className="space-y-6">
              <div className="flex items-center gap-3.5 pb-5 border-b border-stone-300/80">
                <div className="w-9 h-9 rounded-full bg-stone-300 flex items-center justify-center text-stone-700 font-bold shrink-0">
                  ✕
                </div>
                <h3 className="font-['Outfit'] text-xl font-bold text-stone-900">
                  Recepción manual saturada
                </h3>
              </div>

              <ul className="space-y-5 text-stone-700 text-sm sm:text-base">
                <li className="flex items-start gap-3">
                  <span className="text-stone-400 font-bold mt-0.5">•</span>
                  <div>
                    <strong className="text-stone-900 block">Camareros interrumpidos continuamente</strong>
                    <span className="text-stone-600 text-sm">Atender llamadas obliga al personal a desatender el comedor principal, enfriar platos en el pase y demorar la cuenta de las mesas.</span>
                  </div>
                </li>
                <li className="flex items-start gap-3">
                  <span className="text-stone-400 font-bold mt-0.5">•</span>
                  <div>
                    <strong className="text-stone-900 block">Líneas comunicando y reservas sin atender</strong>
                    <span className="text-stone-600 text-sm">Cuando el teléfono comunica repetitivamente durante la hora pico de cenas, un alto porcentaje de comensales cuelga y reserva en otro restaurante.</span>
                  </div>
                </li>
                <li className="flex items-start gap-3">
                  <span className="text-stone-400 font-bold mt-0.5">•</span>
                  <div>
                    <strong className="text-stone-900 block">Agendas de papel sin control centralizado</strong>
                    <span className="text-stone-600 text-sm">Riesgo de errores manuales en teléfonos y fechas al anotar a toda prisa, o falta de registro cuando el encargado está fuera de la barra.</span>
                  </div>
                </li>
                <li className="flex items-start gap-3">
                  <span className="text-stone-400 font-bold mt-0.5">•</span>
                  <div>
                    <strong className="text-stone-900 block">Sin cobertura en días de descanso o madrugada</strong>
                    <span className="text-stone-600 text-sm">Las llamadas recibidas durante festivos, noches o madrugadas quedan completamente sin respuesta hasta la apertura del próximo turno.</span>
                  </div>
                </li>
              </ul>
            </div>
          </div>

          {/* Right Column: Alchify Managed Reception */}
          <div className="bg-white rounded-2xl p-8 sm:p-10 border-2 border-amber-800/40 shadow-xl flex flex-col justify-between">
            <div className="space-y-6">
              <div className="flex items-center justify-between pb-5 border-b border-stone-200">
                <div className="flex items-center gap-3.5">
                  <div className="w-9 h-9 rounded-full bg-amber-800 text-white flex items-center justify-center font-bold shrink-0">
                    ✓
                  </div>
                  <h3 className="text-lg font-bold text-stone-900 leading-snug">
                    Recepción gestionada con <span className="font-['Outfit'] font-bold">Alchi<span className="text-amber-500">fy</span></span>
                  </h3>
                </div>
                <span className="text-xs font-semibold uppercase text-amber-800 bg-amber-50 px-2.5 py-1 rounded-full border border-amber-200/80">
                  Activo 24/7
                </span>
              </div>

              <ul className="space-y-5 text-stone-700 text-sm sm:text-base">
                <li className="flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-amber-800 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900 block">Equipo concentrado exclusivamente en la sala</strong>
                    <span className="text-stone-600 text-sm">El teléfono deja de interrumpir el servicio diario. Los camareros centran su tiempo y atención en atender y atender bien a las mesas sentadas.</span>
                  </div>
                </li>
                <li className="flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-amber-800 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900 block">Atención instantánea de llamadas simultáneas</strong>
                    <span className="text-stone-600 text-sm">Alchi atiende cada llamada al primer tono mediante conversación natural, por mucho que llamen varios comensales a la vez a las ocho de la tarde.</span>
                  </div>
                </li>
                <li className="flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-amber-800 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900 block">Control digitalizado y libre de incompatibilidades</strong>
                    <span className="text-stone-600 text-sm">Comprueba la disponibilidad y evita asignaciones incompatibles al instante consultando su base de datos propia en tiempo real.</span>
                  </div>
                </li>
                <li className="flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-amber-800 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900 block">Reservas registradas los 365 días del año</strong>
                    <span className="text-stone-600 text-sm">Si un cliente llama un domingo por la noche o durante las vacaciones, Alchi le informa del menú y le confirma la mesa en su teléfono para tu regreso.</span>
                  </div>
                </li>
              </ul>
            </div>
          </div>

        </div>
      </div>
    </section>
  );
}
