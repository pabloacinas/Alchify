"use client";

import React from "react";
import { Mic, BookOpen, CalendarCheck, Database, LayoutGrid, Clock, MessageSquare, Sliders } from "lucide-react";

export default function FeaturesGrid() {
  const features = [
    {
      icon: <Mic className="w-5 h-5 text-amber-800" />,
      title: "Conversación fluida y gestión de interrupciones",
      description: "Entiende el contexto y reacciona de forma natural si un comensal altera el día o cambia el número de personas a mitad de la conversación, sin menús numéricos ni locuciones rígidas.",
    },
    {
      icon: <BookOpen className="w-5 h-5 text-amber-800" />,
      title: "Resolución de dudas habituales sobre tu carta",
      description: "Informa puntualmente sobre el horario de cierre de cocina, menú infantil, política sobre mascotas en terraza, precio de menús y alérgenos específicos de cada uno de vuestros platos.",
    },
    {
      icon: <CalendarCheck className="w-5 h-5 text-amber-800" />,
      title: "Creación, modificación y cancelación por teléfono",
      description: "El cliente puede llamar para reservar una mesa por primera vez, para retrasar treinta minutos su llegada o para cancelar. Alchi gestiona estos cambios completos en directo por voz.",
    },
    {
      icon: <Database className="w-5 h-5 text-amber-800" />,
      title: "Base de datos propia con control en tiempo real",
      description: "Trabaja con un libro digital nativo que actualiza el estado del local en cada llamada, comprobando la disponibilidad en tiempo real para evitar asignaciones incompatibles o sobreaforos.",
    },
    {
      icon: <LayoutGrid className="w-5 h-5 text-amber-800" />,
      title: "Asignación de una o varias mesas por grupo",
      description: "Calcula inteligentemente qué mesa individual o combinación de mesas colindantes de tu plano de sala (ejemplo: Mesa 2 + Mesa 3) se adapta al número exacto de comensales que llama.",
    },
    {
      icon: <Clock className="w-5 h-5 text-amber-800" />,
      title: "Propuesta de horarios alternativos libres",
      description: "Cuando la franja solicitada por el cliente ya ha alcanzado la capacidad de sala, ofrece de manera activa los turnos vacantes más cercanos para asegurar la visita en otra hora del servicio.",
    },
    {
      icon: <MessageSquare className="w-5 h-5 text-amber-800" />,
      title: "Confirmaciones y gestión mediante WhatsApp o SMS",
      description: "Envía el mensaje de confirmación al terminar la llamada. A través del mismo chat de WhatsApp o SMS, los comensales pueden responder para confirmar o cancelar sus solicitudes pendientes.",
    },
    {
      icon: <Sliders className="w-5 h-5 text-amber-800" />,
      title: "Ajuste fiel a tus normas operativas de sala",
      description: "Respeta tus políticas relativas al tiempo máximo de cortesía en mesa, horarios límite de reserva por turno y particularidades gastronómicas de tu negocio.",
    },
  ];

  return (
    <section id="funcionalidades" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header (No eyebrow label) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Capacidades pensadas para la <span className="text-amber-800">operativa diaria del local</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            Cada funcionalidad cubre una necesidad real del servicio en restaurante, sin añadidos innecesarios ni promesas técnicas ficticias.
          </p>
        </div>

        {/* Feature Grid (clean without redundant card footers) */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 max-w-7xl mx-auto">
          {features.map((item, index) => (
            <div
              key={index}
              className="bg-white rounded-2xl p-6 border border-stone-300 shadow-xs flex flex-col justify-between"
            >
              <div className="space-y-4">
                <div className="w-10 h-10 rounded-xl bg-stone-100 border border-stone-200 flex items-center justify-center">
                  {item.icon}
                </div>

                <h3 className="font-['Outfit'] font-bold text-lg text-stone-900 leading-snug">
                  {item.title}
                </h3>
                
                <p className="text-stone-600 text-sm leading-relaxed">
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
