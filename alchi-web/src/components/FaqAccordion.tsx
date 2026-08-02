"use client";

import React, { useState } from "react";
import { ChevronDown, HelpCircle, Sparkles } from "lucide-react";

export default function FaqAccordion() {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  const faqs = [
    {
      question: "¿Qué ocurre si un comensal pregunta por platos o detalles que están fuera de un guion estándar?",
      answer:
        "Alchi no utiliza guiones cerrados de «árbol de decisión». Está impulsado por inteligencia conversacional que ha estudiado previamente tu carta completa, ingredientes, vinos, alérgenos y normas del local. Si el comensal hace una pregunta gastronómica espontánea (ej. «¿Lleva ajo la salsa del rosbif?»), Alchi le responderá de forma fluida basándose exactamente en la información verídica de tu cocina.",
    },
    {
      question: "¿Cómo gestiona Alchi las cancelaciones o retrasos de una reserva?",
      answer:
        "Si un cliente llama para avisar de que llegará 20 minutos tarde o para cancelar su mesa, Alchi atiende la petición al instante. En caso de retraso o cambio de hora, verifica en milisegundos si la nueva franja es compatible con tus turnos y actualiza el estado en la base de datos. En caso de cancelación definitiva, libera inmediatamente la mesa para que quede disponible para otros comensales y envía el justificante de cancelación al móvil del usuario.",
    },
    {
      question: "¿Cómo reaccionan al sistema los comensales mayores o las personas poco tecnológicas?",
      answer:
        "De manera sobresaliente. A diferencia de los sistemas online o apps donde las personas mayores se sienten desorientadas, Alchi funciona en el teléfono de toda la vida y habla con voz completamente humana, amable y cálida. El cliente simplemente descuelga su teléfono y habla en voz alta de forma natural, sin tener que pulsar botones numéricos en la pantalla ni navegar por menús web.",
    },
    {
      question: "¿Cómo funciona exactamente la notificación y gestión mediante WhatsApp y SMS?",
      answer:
        "Una vez terminada la reserva por teléfono, Alchi manda un mensaje oficial y profesional con el resumen (fecha, hora, número de comensales y normas del local) al móvil que ha llamado. Además, a través de ese mismo chat, el cliente puede responder fácilmente en cualquier momento para confirmar su asistencia o cancelar solicitudes pendientes, manteniendo el libro digital de sala siempre sincronizado.",
    },
    {
      question: "¿Qué ventajas económicas ofrece frente a contratar una recepcionista telefónica dedicada?",
      answer:
        "Un empleado dedicado en exclusiva al teléfono supone una carga laboral elevada, tiene horarios de trabajo limitados y solo puede atender una llamada a la vez (comunicando cuando llaman varios a la vez a las 20:30h). Alchi funciona las 24 horas del día, los 365 días del año (incluidos festivos y madrugada), puede atender múltiples llamadas de forma simultánea sin comunicar nunca, y permite que todo tu personal laboral se dedique al 100% a facturar y cuidar al cliente sentado en mesa.",
    },
    {
      question: "Mi restaurante ya utiliza un software de reservas. ¿Puede integrarse con Alchi?",
      answer:
        "Las conexiones e integraciones con aplicaciones gastronómicas, libros digitales de reservas o calendarios se estudian y desarrollan de forma personalizada según la arquitectura y el acceso técnico que permita cada proveedor. En nuestro primer estudio gratuito analizaremos la viabilidad de conectar con tu software preexistente.",
    },
  ];

  const toggleAccordion = (index: number) => {
    setOpenIndex(openIndex === index ? null : index);
  };

  return (
    <section id="faq" className="py-24 sm:py-32 bg-[#ebe5dc] text-[#1c1b18] border-b border-stone-300/80 relative">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        
        {/* Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-20">
          <span className="text-xs font-bold uppercase tracking-widest text-amber-900 bg-amber-600/15 px-3.5 py-1.5 rounded-full border border-amber-900/20">
            Resolución de Dudas
          </span>
          <h2 className="font-['Outfit'] text-3xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
            Preguntas Frecuentes de <span className="text-amber-900">Directores y Propietarios</span>
          </h2>
          <p className="text-stone-700 text-base sm:text-lg leading-relaxed pt-2">
            Transparencia total en el funcionamiento operativo de nuestra inteligencia de recepción.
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

        {/* Still have questions banner */}
        <div className="mt-16 text-center">
          <p className="text-sm text-stone-600 font-medium">
            ¿Tienes alguna duda específica sobre el aforo o sistema de tu local?{" "}
            <a
              href="#contacto"
              className="text-amber-900 font-extrabold underline hover:text-amber-800 ml-1"
            >
              Hablemos directamente con tu equipo →
            </a>
          </p>
        </div>

      </div>
    </section>
  );
}
