"use client";

import React from "react";
import { Cpu, FileSpreadsheet, GitMerge, CheckCircle2, ShieldAlert, Layers, ArrowRight } from "lucide-react";

export default function IntegrationsSection() {
  return (
    <section id="integraciones" className="py-24 sm:py-32 bg-[#f3efe8] text-[#1c1b18] border-b border-stone-300/60 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <span className="text-xs font-bold uppercase tracking-widest text-amber-900 bg-amber-600/15 px-3.5 py-1.5 rounded-full border border-amber-900/20">
            Arquitectura e Integración Técnica
          </span>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Se adapta a tu forma de trabajar: <span className="text-amber-900">Digital o Tradicional</span>
          </h2>
          <p className="text-stone-700 text-base sm:text-lg leading-relaxed pt-2">
            Tanto si cuentas con un software digital preexistente como si aún gestionas tus reservas con bolígrafo, libreta u hojas de cálculo, trazamos una hoja de ruta técnica honesta y sin fricciones.
          </p>
        </div>

        {/* Two Integration Avenues Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 sm:gap-12 items-stretch max-w-6xl mx-auto">
          
          {/* Option A: Custom Integration with Existing Software */}
          <div className="bg-white rounded-3xl p-8 sm:p-10 border border-stone-300 shadow-xl flex flex-col justify-between relative overflow-hidden">
            <div className="absolute top-0 right-0 w-36 h-36 bg-amber-700/5 rounded-bl-full pointer-events-none" />
            
            <div className="space-y-6">
              <div className="flex items-center gap-4 pb-6 border-b border-stone-200">
                <div className="w-12 h-12 rounded-2xl bg-amber-950 text-amber-400 flex items-center justify-center shrink-0 shadow-md">
                  <GitMerge className="w-6 h-6" />
                </div>
                <div>
                  <span className="text-xs uppercase tracking-wider text-stone-400 font-bold block">
                    Para Locales Digitalizados
                  </span>
                  <h3 className="font-['Outfit'] text-2xl font-bold text-stone-900">
                    Conexión con tu Software Actual
                  </h3>
                </div>
              </div>

              <p className="text-stone-700 text-sm sm:text-base leading-relaxed">
                Si tu restaurante ya utiliza aplicaciones gastronómicas, libros digitales de reservas, calendarios en la nube o sistemas informáticos internos, evaluamos su conexión de forma personalizada.
              </p>

              <div className="bg-[#faf8f5] p-5 rounded-2xl border border-stone-200 space-y-3">
                <h4 className="text-xs uppercase tracking-wider text-amber-900 font-bold flex items-center gap-1.5">
                  <Cpu className="w-4 h-4 text-amber-800" />
                  <span>Criterio de Rigor Técnico</span>
                </h4>
                <p className="text-stone-600 text-xs sm:text-sm leading-relaxed">
                  Las conexiones con herramientas de terceros se estudian y desarrollan de forma personalizada según la arquitectura y el acceso técnico que permita cada sistema. No prometemos compatibilidades automáticas irreales ni parches inestables.
                </p>
              </div>

              <ul className="space-y-3 text-xs sm:text-sm text-stone-700 font-medium pt-2">
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>Estudio previo de viabilidad técnica y accesos al servidor</span>
                </li>
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span>Sincronización segura sin interferir en tu operativa actual</span>
                </li>
              </ul>
            </div>

            <div className="mt-8 pt-6 border-t border-stone-200 text-center">
              <a
                href="#contacto"
                className="inline-flex items-center gap-2 text-xs uppercase tracking-wider font-extrabold text-amber-900 hover:text-amber-700 transition-colors"
              >
                <span>Consultar viabilidad de mi sistema actual →</span>
              </a>
            </div>
          </div>

          {/* Option B: Turnkey Digital Upgrade for Paper/Excel */}
          <div className="bg-white rounded-3xl p-8 sm:p-10 border-2 border-amber-800/40 shadow-xl shadow-amber-950/5 flex flex-col justify-between relative overflow-hidden">
            <div className="absolute top-0 right-0 w-40 h-40 bg-amber-600/10 rounded-bl-full pointer-events-none" />
            
            <div className="space-y-6">
              <div className="flex items-center justify-between pb-6 border-b border-stone-200">
                <div className="flex items-center gap-4">
                  <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-amber-600 to-amber-800 text-white flex items-center justify-center shrink-0 shadow-md">
                    <FileSpreadsheet className="w-6 h-6" />
                  </div>
                  <div>
                    <span className="text-xs uppercase tracking-wider text-amber-800 font-bold block">
                      Para Agendas de Papel y Excel
                    </span>
                    <h3 className="font-['Outfit'] text-2xl font-bold text-stone-900">
                      Implantación Digital Integral
                    </h3>
                  </div>
                </div>
              </div>

              <p className="text-stone-700 text-sm sm:text-base leading-relaxed">
                Si tu restaurante todavía gestiona las reservas en una libreta de papel, agenda física u hojas de cálculo (Excel), podemos desarrollar e implantar el servicio digital completo para tu negocio desde cero.
              </p>

              <div className="bg-[#faf8f5] p-5 rounded-2xl border border-stone-200 space-y-3">
                <h4 className="text-xs uppercase tracking-wider text-amber-900 font-bold flex items-center gap-1.5">
                  <Layers className="w-4 h-4 text-amber-800" />
                  <span>Qué incluye esta infraestructura</span>
                </h4>
                <p className="text-stone-600 text-xs sm:text-sm leading-relaxed">
                  Dotamos a tu restaurante de base de datos propia, control de disponibilidad en tiempo real, asignación inteligente de mesas y notificaciones automatizadas por WhatsApp y SMS sin necesidad de contratar licencias costosas adicionales.
                </p>
              </div>

              <ul className="space-y-3 text-xs sm:text-sm text-stone-700 font-medium pt-2">
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-amber-800 shrink-0" />
                  <span>Base de datos nativa en nube propia de alta velocidad</span>
                </li>
                <li className="flex items-center gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-amber-800 shrink-0" />
                  <span>Interfaces de gestión o paneles desarrollados a medida según tus necesidades</span>
                </li>
              </ul>
            </div>

            <div className="mt-8 pt-6 border-t border-amber-800/20 text-center bg-amber-500/10 p-4 rounded-2xl">
              <a
                href="#contacto"
                className="inline-flex items-center gap-2 text-xs uppercase tracking-wider font-extrabold text-amber-950 hover:text-amber-800 transition-colors"
              >
                <span>Solicitar propuesta de salto digital para mi local →</span>
              </a>
            </div>
          </div>

        </div>

      </div>
    </section>
  );
}
