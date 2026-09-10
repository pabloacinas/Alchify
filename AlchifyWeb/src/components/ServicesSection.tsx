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
            Atiende mejor.
            <br />
            Gestiona todo desde el mismo sitio.
          </h2>
          <p>
            El asistente de llamadas es la puerta de entrada principal. La app y
            WhatsApp completan el sistema para que cada reserva llegue a la misma
            agenda y siga las mismas reglas.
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
              Conversa con voz hiperrealista, entiende peticiones abiertas y
              actúa sobre el sistema mientras habla con el cliente. Puede
              consultar disponibilidad, asignar mesas, crear, modificar o
              cancelar reservas y responder dudas del restaurante sin depender
              de que alguien del equipo esté libre.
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
            <Link href="/asistente-llamadas" className="service-link">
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
                La agenda y las mesas,
                <br />
                siempre a mano.
              </h3>
              <p>
                El equipo ve y gestiona las reservas desde una única aplicación:
                agenda, disponibilidad, mesas, solicitudes y detalle de cada
                servicio.
              </p>
              <Link href="/aplicacion" className="service-link">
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
                cambios por WhatsApp. El chatbot utiliza el mismo motor de
                reservas y las mismas reglas que el resto de Alchify.
              </p>
              <Link href="/whatsapp" className="service-link">
                Ver WhatsApp IA <ArrowUpRight size={21} />
              </Link>
            </article>
          </div>
        </div>
      </div>
    </section>
  );
}
