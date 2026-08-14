"use client";

import React, { useState } from "react";
import { ChevronDown } from "lucide-react";

export default function FaqAccordion() {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  const faqs = [
    {
      question: "¿Qué ocurre si un comensal pregunta por platos o detalles que están fuera de un guion estándar?",
      answer:
        "Alchi no utiliza guiones rígidos con opciones de teclado. El sistema asocia la información verídica de tu carta, vinos, horarios y alérgenos para conversar con naturalidad. Si el comensal hace una pregunta gastronómica o sobre los servicios del local (ej. «¿Lleva ajo la salsa del rosbif?» o «¿La terraza está climatizada?»), le responderá aportando con exactitud los datos reales de tu negocio.",
    },
    {
      question: "¿Cómo gestiona Alchi las cancelaciones o cambios de hora de una reserva?",
      answer:
        "Si un cliente llama para retrasar su hora de llegada, cambiar el número de comensales o cancelar una mesa, Alchi atiende la petición directamente por voz en la misma llamada. Verifica la nueva disponibilidad y actualiza el estado en la base de datos propia al instante. En caso de cancelación definitiva, libera inmediatamente la mesa en el sistema para que quede libre para otras solicitudes y manda la confirmación de la cancelación a su teléfono.",
    },
    {
      question: "¿Cómo reaccionan al sistema las personas mayores o poco acostumbradas al uso de tecnología?",
      answer:
        "De forma sobresaliente. A diferencia de los motores de reserva online o aplicaciones web que pueden desorientar a ciertos usuarios, Alchi funciona en el teléfono de toda la vida y dialoga con voz completamente humana, amable y cálida. El cliente simplemente habla por teléfono de manera natural, sin tener que pulsar números en una pantalla ni navegar por menús.",
    },
    {
      question: "¿Cómo funcionan las notificaciones y la gestión a través de WhatsApp y SMS?",
      answer:
        "Una vez terminada la reserva por teléfono, Alchi envía al móvil del cliente un mensaje con el resumen de su mesa (día, hora, número de comensales y ubicación en sala). A través de ese mismo chat de WhatsApp o SMS, los comensales pueden responder con comodidad para confirmar o cancelar sus solicitudes pendientes, manteniendo el libro de reservas debidamente actualizado.",
    },
    {
      question: "¿Qué ventajas operativas aporta en comparación con depender exclusivamente de atención telefónica manual?",
      answer:
        "La atención manual tiene horarios limitados, interrumpe constantemente a los camareros durante el turno de cenas y solo permite contestar a un cliente cada vez (comunicando la línea si llaman varios al mismo tiempo). Alchi permanece en funcionamiento las 24 horas del día los 365 días del año (incluyendo madrugadas y festivos), puede responder a múltiples llamadas a la vez sin comunicar nunca y permite que tu equipo de sala dedique el 100% de su atención a cuidar al comensal sentado en mesa.",
    },
    {
      question: <>Mi restaurante ya utiliza un software digital de reservas. ¿Es posible conectarlo con <span className="font-['Outfit'] font-bold">Alchi<span className="text-amber-500">fy</span></span>?</>,
      answer:
        "Las conexiones e integraciones con aplicaciones gastronómicas, libros digitales o calendarios de terceros se estudian y desarrollan de forma personalizada según la arquitectura y el acceso técnico que permita cada proveedor preexistente. En la presentación evaluaremos la viabilidad de conectar el asistente con el software específico que utilices en tu local.",
    },
  ];

  const toggleAccordion = (index: number) => {
    setOpenIndex(openIndex === index ? null : index);
  };

  return (
    <section id="faq" className="py-24 sm:py-32 bg-[#ebe5dc] text-[#1c1b18] border-b border-stone-300/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header (No kicker above title) */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-16">
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Preguntas frecuentes de <span className="text-amber-500">directores y propietarios</span>
          </h2>
          <p className="text-stone-700 text-base sm:text-lg leading-relaxed pt-2">
            Respuestas claras y directas para conocer el funcionamiento operativo y técnico del sistema de recepción.
          </p>
        </div>

        {/* Accordion Grid */}
        <div className="max-w-4xl mx-auto space-y-4">
          {faqs.map((faq, index) => {
            const isOpen = openIndex === index;
            return (
              <div
                key={index}
                className={`rounded-2xl border transition-all duration-200 overflow-hidden shadow-sm ${
                  isOpen
                    ? "bg-white border-amber-800/60 shadow-md"
                    : "bg-white/80 hover:bg-white border-stone-300/90"
                }`}
              >
                <button
                  onClick={() => toggleAccordion(index)}
                  className="w-full text-left p-6 sm:p-7 flex items-center justify-between gap-4 focus:outline-none"
                  aria-expanded={isOpen}
                >
                  <span className="font-['Outfit'] font-extrabold text-stone-900 text-lg sm:text-xl pr-4">
                    {faq.question}
                  </span>
                  <div
                    className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 transition-transform duration-300 ${
                      isOpen
                        ? "bg-amber-800 text-white rotate-180 shadow-md"
                        : "bg-stone-200/80 text-stone-700"
                    }`}
                  >
                    <ChevronDown className="w-5 h-5" />
                  </div>
                </button>

                {isOpen && (
                  <div className="px-6 pb-7 pt-2 text-stone-700 text-sm sm:text-base leading-relaxed border-t border-stone-100 font-normal">
                    {faq.answer}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Support Link */}
        <div className="mt-16 text-center">
          <p className="text-sm text-stone-600 font-medium">
            ¿Tienes alguna consulta particular sobre la distribución de turnos de tu local?{" "}
            <a
              href="#contacto"
              className="text-amber-900 font-extrabold underline hover:text-amber-800 ml-1"
            >
              Hablemos con tu equipo →
            </a>
          </p>
        </div>

      </div>
    </section>
  );
}
