import Link from "next/link";
import {
  ArrowUpRight,
  CalendarDays,
  Check,
  MessageCircle,
  PhoneCall,
} from "lucide-react";

export default function ServicesSection() {
  return (
    <section className="services-section" id="servicios">
      <div className="site-container">
        <span className="alchify-rule-label">Servicios</span>
        <div className="section-heading">
          <h2>
            La reserva entra.
            <br />
            Alchify se encarga de gestionarla.
          </h2>
          <p>
            Los asistentes con IA atienden al cliente por teléfono o WhatsApp y
            trabajan sobre el mismo sistema de reservas. La aplicación mantiene
            al equipo al mando: puede revisar, crear o modificar cualquier
            gestión cuando quiera.
          </p>
        </div>

        <div className="services-layout">
          <article className="service-app" id="servicio-llamadas">
            <div className="service-title">
              <PhoneCall />
              <span>01 / Asistente de llamadas</span>
              <span className="eyebrow">Atención autónoma con IA</span>
            </div>
            <h3>
              Atiende la llamada.
              <br />
              Resuelve la reserva.
            </h3>
            <p>
              Utiliza IA generativa y voz hiperrealista para mantener una
              conversación natural con el cliente y actuar sobre las reservas en
              tiempo real. Puede consultar disponibilidad, asignar mesas, crear,
              modificar o cancelar reservas y responder dudas del restaurante
              sin depender de que alguien del equipo esté libre.
            </p>
            <div className="service-app-features">
              <span>
                <Check size={16} /> IA generativa conversacional
              </span>
              <span>
                <Check size={16} /> Disponibilidad en tiempo real
              </span>
              <span>
                <Check size={16} /> Gestión completa de reservas
              </span>
              <span>
                <Check size={16} /> Reglas y contexto del restaurante
              </span>
            </div>
            <Link href="/asistente-llamadas#inicio" className="service-link">
              Descubre el asistente <ArrowUpRight size={21} />
            </Link>
          </article>

          <div className="services-secondary">
            <article id="servicio-app">
              <div className="service-title">
                <CalendarDays size={20} />
                <span>02 / Alchify App</span>
              </div>
              <h3>
                Todo el control,
                <br />
                siempre disponible.
              </h3>
              <p>
                Agenda, disponibilidad, mesas y solicitudes viven en una sola
                aplicación. El equipo puede consultar cualquier reserva o hacer
                cambios manualmente en cualquier momento.
              </p>
              <Link href="/aplicacion#inicio" className="service-link">
                Conoce Alchify App <ArrowUpRight size={21} />
              </Link>
            </article>

            <article id="servicio-whatsapp">
              <div className="service-title">
                <MessageCircle size={20} />
                <span>03 / WhatsApp IA</span>
              </div>
              <h3>
                Las mismas gestiones,
                <br />
                también por mensaje.
              </h3>
              <p>
                El cliente puede consultar disponibilidad, reservar o hacer
                cambios por WhatsApp. El asistente utiliza el mismo motor de
                reservas y las mismas reglas que el resto de Alchify.
              </p>
              <Link href="/whatsapp#inicio" className="service-link">
                Ver WhatsApp IA <ArrowUpRight size={21} />
              </Link>
            </article>
          </div>
        </div>
      </div>
    </section>
  );
}
