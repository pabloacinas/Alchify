"use client";

import { useState } from "react";
import { ArrowUpRight, ChevronDown } from "lucide-react";
import { SHOW_PUBLIC_COMMERCIAL_INFO } from "@/lib/public-commercial";

const faqs = [
  ["¿Qué diferencia hay entre Alchify App y Alchify AI?", "Alchify App incluye la gestión completa de reservas, disponibilidad, zonas y mesas, con plano interactivo, informes y estadísticas. Alchify AI incluye toda la aplicación y añade el asistente de llamadas y la gestión automática de reservas."],
  ["¿Puedo mantener el número de teléfono de mi restaurante?", "La configuración depende de cómo esté montada la telefonía de tu restaurante. Lo habitual será mantener tu número y desviar las llamadas a Alchify. También podemos configurar una centralita según tus necesidades. Antes de activarlo, acordamos contigo la opción más adecuada para tu operativa."],
  ["¿WhatsApp y SMS están incluidos en el plan?", "Se contratan como complementos independientes para Alchify App o Alchify AI. WhatsApp AI incluye el asistente y las confirmaciones automáticas; SMS permite enviar confirmaciones de reservas.", true],
  ["¿Alchify puede transferir una llamada a una persona?", "Sí. Cuando la conversación requiere la intervención del equipo, Alchify puede transferirla de forma natural al número del restaurante, sin menús ni pedir al cliente que pulse ninguna tecla."],
  ["¿Qué ocurre si un cliente pregunta algo que Alchify no sabe?", "El comportamiento depende de la configuración del restaurante. Puede indicar que no dispone de esa información, solicitar otros datos o derivar la conversación cuando sea necesario."],
  ["¿Cómo sabe si hay una mesa disponible?", "Alchify AI consulta la disponibilidad, las zonas, las mesas y las reglas configuradas para gestionar la reserva automáticamente. Con Alchify App, el equipo gestiona las reservas y la disponibilidad desde la aplicación."],
  ["¿Puedo gestionar una reserva manualmente?", "Sí. El equipo puede consultar, crear y modificar reservas desde Alchify App cuando lo necesite."],
  ["¿Puede gestionar modificaciones y cancelaciones?", "Sí. Por llamada o por los canales habilitados puede localizar una reserva y seguir el proceso configurado para modificarla o cancelarla."],
  ["¿Funciona para varios restaurantes?", SHOW_PUBLIC_COMMERCIAL_INFO
    ? "Sí. Enterprise permite preparar una configuración multiestablecimiento adaptada a cada ubicación y su operativa."
    : "Sí. Podemos preparar una configuración multiestablecimiento adaptada a cada ubicación y su operativa."],
  ["Ya utilizo otro software. ¿Tengo que sustituirlo?", "No necesariamente. Podemos estudiar una integración para utilizar Alchify como capa de atención y automatización sobre tu sistema actual."],
  ["¿Tengo permanencia?", "No. Alchify no requiere permanencia.", true],
  ["¿Qué incluye la garantía de 30 días?", "Durante los primeros 30 días puedes comprobar cómo funciona Alchify en tu negocio. Si decides que no te convence, puedes cancelar y solicitar la devolución de acuerdo con las condiciones de la garantía.", true],
  ["¿Puedo probarlo antes de contratar?", "Sí. Puedes llamar o escribir ahora mismo al restaurante de demostración desde esta web."],
] satisfies readonly (readonly [string, string, boolean?])[];

const visibleFaqs = faqs.filter(([, , commercialOnly]) => SHOW_PUBLIC_COMMERCIAL_INFO || !commercialOnly);

export default function FaqAccordion() {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <section id="faq" className="faq-conversion">
      <div className="site-container">
        <span className="alchify-rule-label">Preguntas frecuentes</span>
        <div className="section-heading">
          <h2>Todo lo que necesitas saber antes de probarlo.</h2>
          <p>{SHOW_PUBLIC_COMMERCIAL_INFO
            ? "Respuestas directas sobre funcionamiento, integración y garantía."
            : "Respuestas directas sobre funcionamiento e integración."}</p>
        </div>
        <div className="faq-list">
          {visibleFaqs.map(([question, answer], index) => {
            const isOpen = openIndex === index;
            return (
              <article key={question}>
                <button
                  id={"faq-question-" + index}
                  className="faq-question"
                  type="button"
                  onClick={() => setOpenIndex(isOpen ? null : index)}
                  aria-expanded={isOpen}
                  aria-controls={"faq-answer-" + index}
                >
                  <span><small>{String(index + 1).padStart(2, "0")}</small>{question}</span>
                  <ChevronDown className={isOpen ? "is-open" : ""} />
                </button>
                <div
                  id={"faq-answer-" + index}
                  className={isOpen ? "faq-answer is-open" : "faq-answer"}
                  aria-hidden={!isOpen}
                  aria-labelledby={"faq-question-" + index}
                  role="region"
                >
                  <div><p>{answer}</p></div>
                </div>
              </article>
            );
          })}
        </div>
        <a href="#contacto" className="inline-arrow-link">
          ¿Tienes otra pregunta? Hablemos <ArrowUpRight size={17} />
        </a>
      </div>
    </section>
  );
}
