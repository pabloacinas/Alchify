import Link from "next/link";
import {
  ArrowUpRight,
  CalendarDays,
  Check,
  MessageCircle,
  PhoneCall,
} from "lucide-react";

const commonFeatures = [
  "Consulta disponibilidad real",
  "Crea, modifica y cancela reservas",
  "Trabaja con las reglas del restaurante",
];

export default function ServicesSection() {
  return (
    <section className="services-section" id="servicios">
      <div className="site-container">
        <span className="alchify-rule-label">Todo Alchify</span>
        <div className="section-heading">
          <h2>Un único sistema para gestionar tus reservas.</h2>
          <p>
            Llamadas, WhatsApp y aplicación dejan de funcionar como herramientas
            independientes. Todo trabaja sobre la misma disponibilidad.
          </p>
        </div>

        <div className="services-layout">
          <article className="service-app" id="servicio-llamadas">
            <div className="service-title">
              <PhoneCall />
              <span>01 / Asistente de llamadas</span>
              <span className="eyebrow">Atención autónoma con IA</span>
            </div>
            <h3>Atiende la llamada. Resuelve la reserva.</h3>
            <p>
              Mantiene una conversación natural, responde preguntas frecuentes
              y gestiona reservas, cambios, cancelaciones o transferencias al
              personal.
            </p>
            <div className="service-app-features">
              {commonFeatures.map((feature) => (
                <span key={feature}><Check size={16} /> {feature}</span>
              ))}
              <span><Check size={16} /> Atiende las 24 horas</span>
            </div>
            <Link href="/asistente-llamadas#inicio" className="service-link">
              Ver asistente de llamadas <ArrowUpRight size={21} />
            </Link>
          </article>

          <div className="services-secondary">
            <article id="servicio-whatsapp">
              <div className="service-title">
                <MessageCircle size={20} />
                <span>02 / WhatsApp con IA</span>
              </div>
              <h3>Las mismas gestiones, también por mensaje.</h3>
              <p>
                Tus clientes pueden reservar y gestionar sus reservas sin
                depender de que alguien esté pendiente del móvil.
              </p>
              <Link href="/whatsapp#inicio" className="service-link">
                Ver WhatsApp con IA <ArrowUpRight size={21} />
              </Link>
            </article>

            <article id="servicio-app">
              <div className="service-title">
                <CalendarDays size={20} />
                <span>03 / Alchify App</span>
              </div>
              <h3>Todo el control, en un único lugar.</h3>
              <p>
                Agenda, disponibilidad, mesas y solicitudes quedan centralizadas
                para que tu equipo consulte o modifique cualquier gestión.
              </p>
              <Link href="/aplicacion#inicio" className="service-link">
                Ver aplicación <ArrowUpRight size={21} />
              </Link>
            </article>
          </div>
        </div>
      </div>
    </section>
  );
}
