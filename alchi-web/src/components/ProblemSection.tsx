"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, PhoneMissed, Clock, BookOpen, UserCheck, VolumeX, Sparkles } from "lucide-react";

export default function ProblemSection() {
  return (
    <section id="problema" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <span className="text-xs font-bold uppercase tracking-widest text-amber-800 bg-amber-600/10 px-3.5 py-1.5 rounded-full border border-amber-800/20">
            El Reto del Servicio Diario
          </span>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Cuando el teléfono suena en pleno turno de cenas, <span className="text-amber-800 underline decoration-amber-500/50 decoration-wavy">alguien siempre pierde.</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            La atención telefónica manual es el mayor cuello de botella en la hostelería profesional. Interrumpir al equipo de sala deteriora la experiencia del comensal sentado, mientras que ignorar el teléfono regala clientes a la competencia.
          </p>
        </div>

        {/* Side by Side Comparison Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 sm:gap-12 items-stretch">
          
          {/* Left Card: Without Alchi (Chaos) */}
          <div className="bg-[#f2eee7] rounded-2xl p-8 sm:p-10 border border-stone-300/80 shadow-sm flex flex-col justify-between relative overflow-hidden group">
            <div className="absolute top-0 right-0 w-32 h-32 bg-red-600/5 rounded-bl-full pointer-events-none" />
            
            <div className="space-y-6">
              <div className="flex items-center justify-between border-b border-stone-300 pb-5">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-red-600/15 flex items-center justify-center text-red-700">
                    <PhoneMissed className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-['Outfit'] text-xl font-bold text-stone-900">Recepción Tradicional Saturada</h3>
                    <span className="text-xs text-red-700 font-semibold">Estrés operativo y pérdida de ingresos</span>
                  </div>
                </div>
              </div>

              <ul className="space-y-4 text-sm sm:text-base text-stone-700">
                <li className="flex items-start gap-3.5">
                  <AlertTriangle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Camareros interrumpidos continuamente:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">Atender una reserva telefónica obliga a dejar platos enfriándose o hacer esperar al cliente en mesa.</p>
                  </div>
                </li>
                <li className="flex items-start gap-3.5">
                  <AlertTriangle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Llamadas no atendidas al comunicar:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">Si la línea está ocupada en horas pico de reserva (12:00-14:00 o 20:00-22:00), el cliente cuelga y llama a otro restaurante.</p>
                  </div>
                </li>
                <li className="flex items-start gap-3.5">
                  <AlertTriangle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Agendas de papel y notas en servilletas:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">Errores al anotar teléfonos, dobles reservas o falta de registro cuando el encargado no está frente a la libreta.</p>
                  </div>
                </li>
                <li className="flex items-start gap-3.5">
                  <AlertTriangle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Cero cobertura fuera del horario laboral:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">Un alto porcentaje de comensales intenta reservar en domingos por la noche o madrugada cuando el local está cerrado.</p>
                  </div>
                </li>
              </ul>
            </div>

            <div className="mt-8 pt-6 border-t border-stone-300/80 bg-stone-200/50 p-4 rounded-xl text-center">
              <p className="text-xs uppercase tracking-wider font-bold text-red-800">
                Resultado: Más de un 25% de reservas potenciales perdidas
              </p>
            </div>
          </div>

          {/* Right Card: With Alchi (Operational Calm) */}
          <div className="bg-white rounded-2xl p-8 sm:p-10 border-2 border-amber-600/40 shadow-xl shadow-amber-900/5 flex flex-col justify-between relative overflow-hidden">
            <div className="absolute top-0 right-0 w-40 h-40 bg-amber-600/10 rounded-bl-full pointer-events-none" />
            
            <div className="space-y-6">
              <div className="flex items-center justify-between border-b border-stone-200 pb-5">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-amber-600/15 flex items-center justify-center text-amber-800">
                    <CheckCircle2 className="w-6 h-6" />
                  </div>
                  <div>
                    <h3 className="font-['Outfit'] text-xl font-bold text-stone-900">Recepción Gestionada con Alchi</h3>
                    <span className="text-xs text-amber-800 font-bold">Calma operativa y máxima rentabilidad</span>
                  </div>
                </div>
                <span className="bg-amber-100 text-amber-900 border border-amber-300 font-bold text-[11px] uppercase px-2.5 py-1 rounded-full">
                  24/7 Activo
                </span>
              </div>

              <ul className="space-y-4 text-sm sm:text-base text-stone-700">
                <li className="flex items-start gap-3.5">
                  <CheckCircle2 className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Equipo 100% concentrado en sala y cocina:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">El teléfono deja de sonar en mitad del servicio. Los camareros dedican toda su energía a vender vino, atender y facturar.</p>
                  </div>
                </li>
                <li className="flex items-start gap-3.5">
                  <CheckCircle2 className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Atención simultánea sin esperas:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">Alchi atiende llamadas de forma fluida e instantánea, dialogando con voz humana con cada comensal al primer tono.</p>
                  </div>
                </li>
                <li className="flex items-start gap-3.5">
                  <CheckCircle2 className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Base de datos digital en tiempo real:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">Comprueba la disponibilidad y evita asignaciones incompatibles al segundo, organizando tus mesas con rigor informático.</p>
                  </div>
                </li>
                <li className="flex items-start gap-3.5">
                  <CheckCircle2 className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
                  <div>
                    <strong className="text-stone-900">Reservas y consultas madrugada y festivos:</strong>
                    <p className="text-stone-600 text-sm mt-0.5">Si un cliente llama a las 23:45 del domingo, Alchi le informa de la carta, le confirma la mesa por WhatsApp y tú la encuentras lista el martes.</p>
                  </div>
                </li>
              </ul>
            </div>

            <div className="mt-8 pt-6 border-t border-amber-600/20 bg-amber-600/10 p-4 rounded-xl text-center">
              <p className="text-xs uppercase tracking-wider font-extrabold text-amber-900">
                Resultado: Cero llamadas desatendidas y un servicio en perfecta armonía
              </p>
            </div>
          </div>

        </div>
      </div>
    </section>
  );
}
