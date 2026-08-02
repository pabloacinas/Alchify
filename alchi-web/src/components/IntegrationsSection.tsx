"use client";

import React from "react";
import { GitMerge, FileSpreadsheet, CheckCircle2 } from "lucide-react";

export default function IntegrationsSection() {
  return (
    <section id="integraciones" className="py-24 sm:py-32 bg-[#f3efe8] text-[#1c1b18] border-b border-stone-300/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header (No kicker above title) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Integraciones y desarrollo según tu <span className="text-amber-800">sistema actual</span>
          </h2>
          <p className="text-stone-700 text-base sm:text-lg leading-relaxed pt-2">
            Tanto si trabajas con un software de gestión previo como si llevas el control de las mesas en una agenda de papel o Excel, definimos un plan de implantación adecuado y honesto.
          </p>
        </div>

        {/* Two Integration Avenues Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 sm:gap-12 items-stretch max-w-5xl mx-auto">
          
          {/* Option A: Custom Integration */}
          <div className="bg-white rounded-3xl p-8 sm:p-10 border border-stone-300 shadow-sm flex flex-col justify-between">
            <div className="space-y-6">
              <div className="flex items-center gap-4 pb-6 border-b border-stone-200">
                <div className="w-12 h-12 rounded-2xl bg-stone-100 border border-stone-300 text-stone-800 flex items-center justify-center shrink-0">
                  <GitMerge className="w-6 h-6 text-amber-800" />
                </div>
                <div>
                  <h3 className="font-['Outfit'] text-2xl font-bold text-stone-900">
                    Conexión con tu software actual
                  </h3>
                  <span className="text-xs text-stone-500 font-medium block mt-0.5">
                    Para locales con herramientas digitales preexistentes
                  </span>
                </div>
              </div>

              <p className="text-stone-700 text-sm sm:text-base leading-relaxed font-normal">
                Si tu restaurante ya gestiona los turnos con aplicaciones informáticas, software de reservas de terceros, calendarios en la nube o sistemas internos preexistentes, estudiamos y desarrollamos su conexión de manera personalizada.
              </p>

              <div className="bg-[#faf8f5] p-5 rounded-2xl border border-stone-200 space-y-2">
                <span className="text-xs font-bold text-stone-800 uppercase tracking-wider block">
                  Criterio de viabilidad técnica
                </span>
                <p className="text-stone-600 text-xs sm:text-sm leading-relaxed">
                  Las conexiones con herramientas de terceros no se presentan como una compatibilidad automática ni universal. Se estudian de forma individualizada de acuerdo a la arquitectura y el acceso técnico que permita tu sistema actual.
                </p>
              </div>

              <ul className="space-y-3 text-xs sm:text-sm text-stone-700 pt-2">
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>Análisis del acceso técnico y de la estructura de tu sistema</span>
                </li>
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>Desarrollo de sincronización personalizado según viabilidad</span>
                </li>
              </ul>
            </div>

            <div className="mt-8 pt-6 border-t border-stone-200">
              <a
                href="#contacto"
                className="text-amber-800 hover:text-amber-900 font-bold text-sm transition-colors block text-center"
              >
                Consultar viabilidad para mi software actual →
              </a>
            </div>
          </div>

          {/* Option B: Digital Setup for Paper/Excel */}
          <div className="bg-white rounded-3xl p-8 sm:p-10 border-2 border-amber-800/40 shadow-lg flex flex-col justify-between">
            <div className="space-y-6">
              <div className="flex items-center gap-4 pb-6 border-b border-stone-200">
                <div className="w-12 h-12 rounded-2xl bg-amber-800 text-white flex items-center justify-center shrink-0 shadow-sm">
                  <FileSpreadsheet className="w-6 h-6" />
                </div>
                <div>
                  <h3 className="font-['Outfit'] text-2xl font-bold text-stone-900">
                    Desarrollo e implantación digital
                  </h3>
                  <span className="text-xs text-amber-800 font-bold block mt-0.5">
                    Para restaurantes con agenda de papel o Excel
                  </span>
                </div>
              </div>

              <p className="text-stone-700 text-sm sm:text-base leading-relaxed font-normal">
                Si tu establecimiento todavía controla la disponibilidad e historial de reservas en una libreta en papel, agenda de sala u hojas de cálculo (Excel), desarrollamos e implantamos el servicio digital completo para tu negocio.
              </p>

              <div className="bg-[#faf8f5] p-5 rounded-2xl border border-stone-200 space-y-2">
                <span className="text-xs font-bold text-stone-800 uppercase tracking-wider block">
                  Dotación digital del servicio
                </span>
                <p className="text-stone-600 text-xs sm:text-sm leading-relaxed">
                  El proyecto se estructura para dotar a tu negocio de base de datos propia, comprobación de disponibilidad por aforo en tiempo real y envío automatizado de notificaciones de confirmación sin necesidad de software intermedio.
                </p>
              </div>

              <ul className="space-y-3 text-xs sm:text-sm text-stone-700 pt-2">
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-amber-800 shrink-0" />
                  <span>Base de datos nativa para gestión centralizada en tiempo real</span>
                </li>
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-amber-800 shrink-0" />
                  <span>Interfaces de consulta adaptadas a las necesidades de tu operativa</span>
                </li>
              </ul>
            </div>

            <div className="mt-8 pt-6 border-t border-stone-200 bg-amber-50/50 -mx-10 -mb-10 p-6 rounded-b-3xl text-center border-t-amber-800/20">
              <a
                href="#contacto"
                className="text-amber-950 hover:text-amber-800 font-bold text-sm transition-colors block"
              >
                Solicitar propuesta de implantación digital →
              </a>
            </div>
          </div>

        </div>

      </div>
    </section>
  );
}
