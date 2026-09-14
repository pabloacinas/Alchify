"use client";

import { useState } from "react";
import { ArrowUpRight, ChevronDown } from "lucide-react";

const faqs = [
  ["¿Tengo que cambiar el número de teléfono del restaurante?", "No. Puedes mantener tu número habitual y desviar las llamadas a Alchify."],
  ["¿Alchify puede transferir una llamada a una persona?", "Sí. Puedes definir las situaciones en las que el asistente debe transferir la llamada al restaurante."],
  ["¿Qué ocurre si un cliente pregunta algo que Alchify no sabe?", "El comportamiento depende de la configuración del restaurante. Puede indicar que no dispone de esa información, solicitar otros datos o derivar la conversación cuando sea necesario."],
  ["¿Cómo sabe si hay una mesa disponible?", "Consulta la disponibilidad, las zonas, las mesas y las reglas configuradas antes de confirmar una reserva o un cambio."],
  ["¿Puedo gestionar una reserva manualmente?", "Sí. El equipo puede consultar, crear y modificar reservas desde Alchify App cuando lo necesite."],
  ["¿Puede gestionar modificaciones y cancelaciones?", "Sí. Por llamada o por los canales habilitados puede localizar una reserva y seguir el proceso configurado para modificarla o cancelarla."],
  ["¿Funciona para varios restaurantes?", "Sí. Alchify está preparado para trabajar con diferentes ubicaciones y configuraciones."],
  ["Ya utilizo otro software. ¿Tengo que sustituirlo?", "No necesariamente. Podemos estudiar una integración para utilizar Alchify como capa de atención y automatización sobre tu sistema actual."],
  ["¿Tengo permanencia?", "No. Alchify no requiere permanencia."],
  ["¿Qué incluye la garantía de 30 días?", "Durante los primeros 30 días puedes comprobar cómo funciona Alchify en tu negocio. Si decides que no te convence, puedes cancelar y solicitar la devolución de acuerdo con las condiciones de la garantía."],
  ["¿Puedo probarlo antes de contratar?", "Sí. Puedes llamar o escribir ahora mismo al restaurante de demostración desde esta web."],
] as const;

export default function FaqAccordion() {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <section id="faq" className="faq-conversion">
      <div className="site-container">
        <span className="alchify-rule-label">Preguntas frecuentes</span>
        <div className="section-heading">
          <h2>Todo lo que necesitas saber antes de probarlo.</h2>
          <p>Respuestas directas sobre funcionamiento, integración y garantía.</p>
        </div>
        <div className="faq-list">
          {faqs.map(([question, answer], index) => {
            const isOpen = openIndex === index;
            return (
              <article key={question}>
                <button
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
