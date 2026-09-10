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
        <span className="alchify-rule-label">Los servicios</span>
        <div className="section-heading">
          <h2>
            Una sala conectada.
            <br />
            Un equipo más libre.
          </h2>
          <p>
            Elige cómo quieres trabajar. Alchify conecta la atención al cliente
            con la gestión de tus reservas.
          </p>
        </div>
        <div className="services-layout">
          <article className="service-app" id="servicio-app">
            <div className="service-title">
              <CalendarDays />
              <span>01 / Alchify App</span>
              <span className="eyebrow">El centro de tu sala</span>
            </div>
            <h3>
              Todo el servicio.
              <br />
              De un vistazo.
            </h3>
            <p>
              Agenda, disponibilidad y mesas en un mismo lugar. Consulta una
              reserva y encuentra los detalles que necesitas, justo cuando los
              necesitas.
            </p>
            <div className="service-app-features">
              <span>
                <Check size={16} /> Agenda con filtros
              </span>
              <span>
                <Check size={16} /> Una o varias mesas
              </span>
              <span>
                <Check size={16} /> Detalle de cada reserva
              </span>
              <span>
                <Check size={16} /> Solicitudes en Basic
              </span>
            </div>
            <Link href="/aplicacion" className="service-link">
              Entra en Alchify App <ArrowUpRight size={21} />
            </Link>
          </article>
          <div className="services-secondary">
            <article id="servicio-llamadas">
              <div className="service-title">
                <PhoneCall size={20} />
                <span>02 / Asistente de llamadas</span>
              </div>
              <h3>
                Al otro lado,
                <br />
                Alchi.
              </h3>
              <p>
                Atiende con voz natural, consulta información del restaurante y
                gestiona reservas siguiendo tus horarios y reglas.
              </p>
              <Link href="/asistente-llamadas" className="service-link">
                Descubre el asistente <ArrowUpRight size={21} />
              </Link>
            </article>
            <article id="servicio-whatsapp">
              <div className="service-title">
                <MessageCircle size={20} />
                <span>03 / WhatsApp IA</span>
              </div>
              <h3>
                La reserva empieza
                <br />
                con un mensaje.
              </h3>
              <p>
                Consulta disponibilidad, reserva y gestiona cambios por
                WhatsApp. Un complemento conversacional para cualquier plan.
              </p>
              <Link href="/whatsapp" className="service-link">
                Abre la conversación <ArrowUpRight size={21} />
              </Link>
            </article>
          </div>
        </div>
      </div>
    </section>
  );
}
