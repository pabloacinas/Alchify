"use client";

import React from "react";
import { Mic, BookOpen, CalendarCheck, Database, LayoutGrid, Clock, MessageSquare, Sliders } from "lucide-react";

export default function FeaturesGrid() {
  const features = [
    {
      icon: <Mic className="w-6 h-6 text-amber-800" />,
      title: "Conversación Natural Sin Menús Rígidos",
      description: "Despídete del tedioso «pulse 1, pulse 2». Alchi mantiene un diálogo fluido de voz humana, comprendiendo acentos, pausas e interrupciones espontáneas del cliente con total naturalidad.",
      badge: "Voz en Tiempo Real",
    },
    {
      icon: <BookOpen className="w-6 h-6 text-amber-800" />,
      title: "Conocimiento de Carta, Horarios y Servicios",
      description: "Responde al segundo a dudas sobre alérgenos, opciones veganas, precios del menú del día, horarios de cocina o normas sobre mascotas y carritos en terraza.",
      badge: "Gastronomía Inteligente",
    },
    {
      icon: <CalendarCheck className="w-6 h-6 text-amber-800" />,
      title: "Creación, Modificación y Cancelación por Voz",
      description: "El cliente puede llamar para reservar por primera vez o para retrasar media hora una reserva existente. Alchi gestiona altas y modificaciones completas en directo por teléfono.",
      badge: "Autonomía 24/7",
    },
    {
      icon: <Database className="w-6 h-6 text-amber-800" />,
      title: "Base de Datos Propia y Control en Tiempo Real",
      description: "Alchi se apoya en una rigurosa base de datos real que registra cada evento de inmediato, verificando los turnos de servicio al instante sin márgenes de error ni demoras.",
      badge: "Precisión Informática",
    },
    {
      icon: <LayoutGrid className="w-6 h-6 text-amber-800" />,
      title: "Asignación de Una o Varias Mesas por Grupo",
      description: "Si un grupo de 8 comensales solicita sitio en el salón principal, el sistema calcula inteligentemente la unión de mesas disponibles (ej. Mesa 2 + Mesa 3) optimizando tu aforo.",
      badge: "Optimización de Sala",
    },
    {
      icon: <Clock className="w-6 h-6 text-amber-800" />,
      title: "Propuesta Proactiva de Horarios Alternativos",
      description: "Cuando el turno solicitado está completo, Alchi no se limita a rechazar; ofrece proactivamente alternativas disponibles (ej. «Las 21:30 están completas, ¿te vendrían bien las 22:15?»).",
      badge: "Máxima Conversión",
    },
    {
      icon: <MessageSquare className="w-6 h-6 text-amber-800" />,
      title: "Confirmaciones y Gestión por WhatsApp o SMS",
      description: "Envía el resumen de la reserva al móvil del cliente. A través de WhatsApp o SMS, los comensales pueden responder para confirmar su asistencia o cancelar solicitudes pendientes sin llamar.",
      badge: "Multicanalidad",
    },
    {
      icon: <Sliders className="w-6 h-6 text-amber-800" />,
      title: "Personalización Absoluta al ADN del Local",
      description: "Desde el saludo inicial hasta el tono y cortesía del lenguaje. Todo el comportamiento de Alchi se ajusta al milímetro para respetar las reglas de tu salón y la identidad de tu marca.",
      badge: "Hecho a Medida",
    },
  ];

  return (
    <section id="funcionalidades" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <span className="text-xs font-bold uppercase tracking-widest text-amber-800 bg-amber-600/10 px-3.5 py-1.5 rounded-full border border-amber-800/20">
            Capacidades del Sistema
          </span>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            La Suite de Inteligencia para la <span className="text-amber-800">Recepción de tu Restaurante</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            Diseñado específicamente por y para la hostelería profesional, cubriendo todas las variables operativas del servicio sin promesas irreales.
          </p>
        </div>

        {/* Modular Feature Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {features.map((item, index) => (
            <div
              key={index}
              className="bg-white rounded-2xl p-6 border border-stone-300 shadow-sm hover:shadow-lg hover:border-amber-700/50 transition-all duration-200 flex flex-col justify-between group relative overflow-hidden"
            >
              <div>
                {/* Header item */}
                <div className="flex items-center justify-between mb-5">
                  <div className="w-12 h-12 rounded-xl bg-[#faf8f5] border border-stone-200 flex items-center justify-center group-hover:bg-amber-50 group-hover:scale-105 transition-all">
                    {item.icon}
                  </div>
                  <span className="text-[10px] uppercase font-mono font-semibold tracking-wider text-amber-900 bg-amber-100/80 px-2.5 py-0.5 rounded border border-amber-200">
                    {item.badge}
                  </span>
                </div>

                {/* Title & description */}
                <h3 className="font-['Outfit'] font-bold text-lg text-stone-900 mb-2 group-hover:text-amber-900 transition-colors">
                  {item.title}
                </h3>
                <p className="text-stone-600 text-sm leading-relaxed">
                  {item.description}
                </p>
              </div>

              {/* Bottom decorative bar */}
              <div className="pt-4 mt-6 border-t border-stone-100 flex items-center justify-between text-[11px] text-stone-400">
                <span>Capacidad Nativa</span>
                <span className="text-amber-800 font-bold opacity-0 group-hover:opacity-100 transition-opacity">
                  Activa ✓
                </span>
              </div>
            </div>
          ))}
        </div>

      </div>
    </section>
  );
}
