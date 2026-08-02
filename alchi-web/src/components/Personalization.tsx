"use client";

import React, { useState } from "react";
import { Utensils, Wine, Pizza, CheckCircle, Sparkles, Volume2, Sliders, Clock, Shield } from "lucide-react";

export default function Personalization() {
  const [selectedTab, setSelectedTab] = useState(0);

  const profiles = [
    {
      name: "Alta Cocina & Fine Dining",
      restaurant: "L'Ermitage Gastronómico",
      icon: <Wine className="w-5 h-5 text-amber-800" />,
      tone: "Formal, exquisito y pausado",
      greeting: "«Buenas noches, le atiende el asistente virtual de reserva de L'Ermitage Gastronómico. Será un verdadero placer ayudarle con su mesa para esta noche.»",
      rules: "Cortesía máxima de 15 minutos en mesa. Información proactiva sobre código de vestimenta (Smart Casual) y menú degustación del Chef.",
      layout: "Mesas aisladas con amplia separación acústica; sin agrupaciones de mesas superiores a 6 comensales en salón principal.",
      highlightColor: "border-amber-700/50 bg-amber-50/40",
    },
    {
      name: "Mesón & Trattoria Familiar",
      restaurant: "Trattoria Da Marco & Pasta",
      icon: <Utensils className="w-5 h-5 text-amber-800" />,
      tone: "Cálido, hospitalario y cercano",
      greeting: "«¡Ciao, buenas tardes! Bienvenido a Trattoria Da Marco, la casa de la pasta fresca de la Nonna. ¿Para cuántas personas preparamos mesa hoy?»",
      rules: "Permite mascotas en terraza exterior climatizada. Respuestas rápidas sobre carta sin gluten y tronas para niños pequeños.",
      layout: "Flexibilidad total de unión de mesas en salón familiar para grupos numerosos (hasta 16 comensales).",
      highlightColor: "border-orange-700/50 bg-orange-50/40",
    },
    {
      name: "Bistro & Pizzería Urbana",
      restaurant: "Azimut Bistro & Cocktail Bar",
      icon: <Pizza className="w-5 h-5 text-amber-800" />,
      tone: "Ágil, moderno y dinámico",
      greeting: "«¡Hola! ¿Qué tal? Estás llamando al sistema de reservas de Azimut Bistro Bar. Dime, ¿qué día te gustaría pasarte a cenar y cuántos sois?»",
      rules: "Gestión rigurosa por dobles turnos de cena (1er turno 20:30h · 2o turno 22:30h) para maximizar la rotación en fin de semana.",
      layout: "Mesas altas de cóctel en barra de sala y mesas bajas en comedor interior con reserva por separado.",
      highlightColor: "border-amber-600/50 bg-amber-50/30",
    },
  ];

  const current = profiles[selectedTab];

  return (
    <section id="personalizacion" className="py-24 sm:py-32 bg-[#faf8f5] text-[#1c1b18] border-b border-stone-200/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <span className="text-xs font-bold uppercase tracking-widest text-amber-800 bg-amber-600/10 px-3.5 py-1.5 rounded-full border border-amber-800/20">
            Identidad Gastronómica Independiente
          </span>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Personalización completa al <span className="text-amber-800">ADN de tu restaurante</span>
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed pt-2">
            Alchi no impone plantillas robóticas uniformes. Su inteligencia se moldea para sonar exactamente como deseas, respetando tus normas, tu carta y el alma de tu local.
          </p>
        </div>

        {/* Profile Selector Tabs */}
        <div className="flex flex-wrap items-center justify-center gap-3 mb-12 max-w-4xl mx-auto">
          {profiles.map((p, index) => (
            <button
              key={p.name}
              onClick={() => setSelectedTab(index)}
              className={`flex items-center gap-2.5 px-6 py-3.5 rounded-full font-bold text-sm sm:text-base transition-all duration-200 shadow-sm ${
                selectedTab === index
                  ? "bg-amber-800 text-white shadow-lg shadow-amber-900/20 scale-105"
                  : "bg-white text-stone-700 border border-stone-300 hover:border-amber-700/50 hover:bg-stone-50"
              }`}
            >
              <div className={selectedTab === index ? "text-white" : "text-amber-800"}>
                {p.icon}
              </div>
              <span>{p.name}</span>
            </button>
          ))}
        </div>

        {/* Selected Profile Showcase Card */}
        <div className="bg-white rounded-3xl border border-stone-300 shadow-xl p-8 sm:p-12 max-w-5xl mx-auto relative overflow-hidden transition-all duration-300">
          <div className="absolute -right-20 -top-20 w-80 h-80 bg-amber-500/5 rounded-full pointer-events-none blur-3xl" />

          {/* Title bar of selected */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-8 border-b border-stone-200 mb-8">
            <div>
              <span className="text-xs uppercase tracking-wider text-stone-400 font-bold block mb-1">
                Ejemplo de Implantación Replicada
              </span>
              <h3 className="font-['Outfit'] text-2xl sm:text-3xl font-extrabold text-stone-900">
                {current.restaurant}
              </h3>
            </div>
            <div className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#faf8f5] border border-amber-700/30 text-amber-900 text-xs sm:text-sm font-bold shadow-2xs">
              <Sliders className="w-4 h-4 text-amber-800" />
              <span>Tono: {current.tone}</span>
            </div>
          </div>

          {/* 3 Grid Pillars of Personalization */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 text-left">
            
            {/* Greeting */}
            <div className="space-y-3 bg-[#faf8f5] p-6 rounded-2xl border border-stone-200 shadow-xs">
              <div className="flex items-center gap-2 text-amber-800 font-bold text-sm uppercase tracking-wider">
                <Volume2 className="w-5 h-5" />
                <span>Saludo Inicial y Voz</span>
              </div>
              <p className="text-stone-800 font-semibold text-sm sm:text-base leading-relaxed italic bg-white p-4 rounded-xl border border-stone-200 shadow-inner">
                {current.greeting}
              </p>
              <p className="text-xs text-stone-500 pt-1">
                * Calibración acústica cálida sin retardo conversacional.
              </p>
            </div>

            {/* Rules */}
            <div className="space-y-3 bg-[#faf8f5] p-6 rounded-2xl border border-stone-200 shadow-xs">
              <div className="flex items-center gap-2 text-amber-800 font-bold text-sm uppercase tracking-wider">
                <Shield className="w-5 h-5" />
                <span>Normativas y Carta</span>
              </div>
              <p className="text-stone-700 text-sm sm:text-base leading-relaxed font-medium">
                {current.rules}
              </p>
              <div className="pt-2 flex items-center gap-2 text-xs text-emerald-800 font-bold">
                <CheckCircle className="w-4 h-4 text-emerald-700" />
                <span>Políticas 100% respetadas</span>
              </div>
            </div>

            {/* Table layout */}
            <div className="space-y-3 bg-[#faf8f5] p-6 rounded-2xl border border-stone-200 shadow-xs">
              <div className="flex items-center gap-2 text-amber-800 font-bold text-sm uppercase tracking-wider">
                <Clock className="w-5 h-5" />
                <span>Lógica de Mesas y Turnos</span>
              </div>
              <p className="text-stone-700 text-sm sm:text-base leading-relaxed font-medium">
                {current.layout}
              </p>
              <div className="pt-2 flex items-center gap-2 text-xs text-amber-900 font-bold">
                <CheckCircle className="w-4 h-4 text-amber-800" />
                <span>Optimización inteligente por aforo</span>
              </div>
            </div>

          </div>

          {/* Footer badge */}
          <div className="mt-10 pt-6 border-t border-stone-200/80 flex flex-col sm:flex-row items-center justify-between text-xs sm:text-sm text-stone-600 gap-4">
            <span className="font-semibold text-stone-800">
              ¿Tu restaurante tiene normas especiales o distribuciones complejas? Alchi se adapta a tus necesidades exactas.
            </span>
            <a
              href="#contacto"
              className="text-amber-800 font-extrabold hover:underline whitespace-nowrap uppercase tracking-wider text-xs"
            >
              Consultar adaptación para mi local →
            </a>
          </div>

        </div>

      </div>
    </section>
  );
}
