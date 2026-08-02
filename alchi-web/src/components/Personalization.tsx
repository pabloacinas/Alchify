"use client";

import React, { useState } from "react";
import { Utensils, Wine, Pizza, CheckCircle, Volume2, Shield, Clock } from "lucide-react";

export default function Personalization() {
  const [selectedTab, setSelectedTab] = useState(0);

  const profiles = [
    {
      name: "Alta Cocina y Gastronómico",
      restaurant: "L'Ermitage Gastronómico",
      icon: <Wine className="w-5 h-5 text-amber-800" />,
      tone: "Pausado, exquisito y formal",
      greeting: "«Buenas tardes, ha contactado con L'Ermitage Gastronómico. Será un placer atender su solicitud de reserva para esta semana.»",
      rules: "Informa sobre el código de vestimenta del restaurante y la cortesía límite de 15 minutos para ocupar la mesa tras la hora de inicio del turno.",
      layout: "Mesas separadas por privacidad en sala; las agrupaciones de mesas en línea de más de seis personas se desvían al salón privado reservado.",
    },
    {
      name: "Trattoria y Mesón Familiar",
      restaurant: "Trattoria Da Marco & Pasta",
      icon: <Utensils className="w-5 h-5 text-amber-800" />,
      tone: "Cercano, cordial y acogedor",
      greeting: "«¡Buenas tardes! Bienvenido a Trattoria Da Marco, el restaurante de pasta tradicional italiana. ¿Para qué día y cuántas personas preparamos mesa?»",
      rules: "Confirma al instante qué zonas exteriores de terraza admiten mascotas y resuelve preguntas inmediatas sobre platos de pasta sin gluten y tronas infantiles.",
      layout: "Unión flexible de mesas contiguas en el salón comedor principal para acomodar almuerzos o cenas familiares y grupos numerosos.",
    },
    {
      name: "Bistro y Pizzería Urbana",
      restaurant: "Azimut Bistro Bar",
      icon: <Pizza className="w-5 h-5 text-amber-800" />,
      tone: "Ágil, dinámico y directo",
      greeting: "«¡Hola, buenas tardes! Estás llamando al sistema de reservas de Azimut Bistro. Dime, ¿para qué día de esta semana buscabas sitio y cuántos sois?»",
      rules: "Gestión estricta mediante turnos dobles en fines de semana (primer turno a las 20:30h y segundo a las 22:30h) para garantizar la rotación habitual de mesas.",
      layout: "Distinción al reservar entre mesas altas de cóctel en la zona de barra y mesas bajas convencionales en el comedor interior.",
    },
  ];

  const current = profiles[selectedTab];

  return (
    <section id="personalizacion" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header (No kicker above title) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Se adapta a la identidad y al <span className="text-amber-800">tono de tu restaurante</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            El asistente no aplica fórmulas rígidas ni respuestas prefabricadas. Su estilo de comunicación, saludo y vocabulario se configuran para respetar el carácter de tu negocio.
          </p>
        </div>

        {/* Profile Selector Tabs */}
        <div className="flex flex-wrap items-center justify-center gap-3 mb-12 max-w-4xl mx-auto">
          {profiles.map((p, index) => (
            <button
              key={p.name}
              onClick={() => setSelectedTab(index)}
              className={`flex items-center gap-2.5 px-6 py-3.5 rounded-full font-bold text-sm sm:text-base transition-all duration-200 ${
                selectedTab === index
                  ? "bg-amber-800 text-white shadow-md"
                  : "bg-white text-stone-700 border border-stone-300 hover:border-amber-800 hover:bg-stone-50"
              }`}
            >
              <div className={selectedTab === index ? "text-white" : "text-amber-800"}>
                {p.icon}
              </div>
              <span>{p.name}</span>
            </button>
          ))}
        </div>

        {/* Selected Profile Card */}
        <div className="bg-white rounded-3xl border border-stone-300 shadow-lg p-8 sm:p-12 max-w-5xl mx-auto">
          
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-8 border-b border-stone-200 mb-8">
            <div>
              <h3 className="font-['Outfit'] text-2xl sm:text-3xl font-extrabold text-stone-900">
                {current.restaurant}
              </h3>
              <span className="text-sm text-stone-500 font-medium mt-0.5 block">
                Ejemplo de configuración y normas
              </span>
            </div>
            <div className="px-4 py-2 rounded-xl bg-stone-100 border border-stone-200 text-stone-800 text-xs sm:text-sm font-semibold">
              Tono de voz: <strong>{current.tone}</strong>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 text-left">
            
            {/* Greeting */}
            <div className="space-y-3 bg-[#faf8f5] p-6 rounded-2xl border border-stone-200">
              <div className="flex items-center gap-2 text-amber-800 font-bold text-sm">
                <Volume2 className="w-5 h-5" />
                <span>Saludo de bienvenida</span>
              </div>
              <p className="text-stone-800 text-sm sm:text-base leading-relaxed italic bg-white p-4 rounded-xl border border-stone-200 shadow-inner">
                {current.greeting}
              </p>
            </div>

            {/* Rules */}
            <div className="space-y-3 bg-[#faf8f5] p-6 rounded-2xl border border-stone-200">
              <div className="flex items-center gap-2 text-amber-800 font-bold text-sm">
                <Shield className="w-5 h-5" />
                <span>Normas y carta</span>
              </div>
              <p className="text-stone-700 text-sm sm:text-base leading-relaxed font-normal">
                {current.rules}
              </p>
            </div>

            {/* Table layout */}
            <div className="space-y-3 bg-[#faf8f5] p-6 rounded-2xl border border-stone-200">
              <div className="flex items-center gap-2 text-amber-800 font-bold text-sm">
                <Clock className="w-5 h-5" />
                <span>Lógica en el plano de sala</span>
              </div>
              <p className="text-stone-700 text-sm sm:text-base leading-relaxed font-normal">
                {current.layout}
              </p>
            </div>

          </div>

          <div className="mt-10 pt-6 border-t border-stone-200 flex flex-col sm:flex-row items-center justify-between text-xs sm:text-sm text-stone-600 gap-4">
            <span>
              La inteligencia se calibra en función del tipo de servicio, el número de salones y los turnos habituales del local.
            </span>
            <a
              href="#contacto"
              className="text-amber-800 font-bold hover:underline whitespace-nowrap"
            >
              Consultar adaptación para mi local →
            </a>
          </div>

        </div>

      </div>
    </section>
  );
}
