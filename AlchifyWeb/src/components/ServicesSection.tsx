import Link from "next/link";
import {
  ArrowUpRight,
  CalendarDays,
  Check,
  MessageCircle,
  PhoneCall,
  RefreshCw,
  Table2,
} from "lucide-react";

const commonFeatures = [
  "Consulta disponibilidad real",
  "Crea, modifica y cancela reservas",
  "Trabaja con las reglas del restaurante",
];

export default function ServicesSection() {
  return (
    <section className="services-section services-v2" id="servicios">
      <div className="site-container">
        <span className="alchify-rule-label">Todo Alchify</span>
        <div className="section-heading">
          <h2>Un único sistema para gestionar tus <em>reservas.</em></h2>
          <p>
            Llamadas, WhatsApp y aplicación dejan de funcionar como herramientas
            independientes. Todo trabaja sobre la misma disponibilidad.
          </p>
        </div>

        <div className="services-bento">
          <article className="service-card service-call" id="servicio-llamadas">
            <div className="service-title">
              <PhoneCall />
              <span>01 / Asistente de llamadas</span>
              <span className="eyebrow">Atención autónoma con IA</span>
            </div>
            <div className="service-card-grid">
              <div className="service-card-copy">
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
              </div>

              <div className="call-ui" aria-hidden="true">
                <div className="call-ui-head">
                  <span className="call-avatar"><PhoneCall size={18} /></span>
                  <div><small>Llamada entrante</small><strong>Cliente · 22:14</strong></div>
                  <span className="call-live">En curso</span>
                </div>
                <div className="call-waveform">
                  {[18, 34, 22, 48, 30, 58, 36, 45, 24, 52, 33, 20].map((height, index) => (
                    <i key={index} style={{ height }} />
                  ))}
                </div>
                <div className="call-ui-actions">
                  <span><CalendarDays size={15} /> Disponibilidad consultada</span>
                  <span><Table2 size={15} /> Mesa 08 asignada</span>
                </div>
                <div className="call-ui-confirmed"><Check size={16} /> Reserva confirmada</div>
              </div>
            </div>
            <Link href="/asistente-llamadas#inicio" className="service-link">
              Ver asistente de llamadas <ArrowUpRight size={21} />
            </Link>
          </article>

          <article className="service-card service-whatsapp" id="servicio-whatsapp">
            <div className="service-title">
              <MessageCircle size={20} />
              <span>02 / WhatsApp con IA</span>
            </div>
            <h3>Las mismas gestiones, también por mensaje.</h3>
            <p>
              Tus clientes pueden reservar y gestionar sus reservas sin
              depender de que alguien esté pendiente del móvil.
            </p>
            <div className="service-mini-ui whatsapp-ui" aria-hidden="true">
              <span>¿Tenéis mesa para cuatro a las 22:00?</span>
              <span>Sí. Tengo disponibilidad en interior.</span>
              <strong><Check size={14} /> Reserva confirmada</strong>
            </div>
            <Link href="/whatsapp#inicio" className="service-link">
              Ver WhatsApp con IA <ArrowUpRight size={21} />
            </Link>
          </article>

          <article className="service-card service-app-card" id="servicio-app">
            <div className="service-title">
              <CalendarDays size={20} />
              <span>03 / Alchify App</span>
            </div>
            <h3>Todo el control, en un único lugar.</h3>
            <p>
              Agenda, disponibilidad, mesas y solicitudes quedan centralizadas
              para que tu equipo consulte o modifique cualquier gestión.
            </p>
            <div className="service-mini-ui app-ui" aria-hidden="true">
              <div className="app-ui-top"><span>Hoy · Cena</span><strong>12 reservas</strong></div>
              <div className="app-ui-reservation"><span>21:30</span><div><strong>Rosario Díaz</strong><small>6 personas · Terraza</small></div><Table2 size={15} /></div>
              <div className="app-ui-reservation"><span>22:00</span><div><strong>Carlos Vega</strong><small>4 personas · Interior</small></div><Table2 size={15} /></div>
            </div>
            <Link href="/aplicacion#inicio" className="service-link">
              Ver aplicación <ArrowUpRight size={21} />
            </Link>
          </article>
        </div>

        <div className="service-engine" id="ecosistema-alchify">
          <div className="service-engine-copy">
            <RefreshCw size={28} aria-hidden="true" />
            <h3>Un solo motor mantiene todo sincronizado.</h3>
            <p>
              Cada canal consulta la misma disponibilidad y aplica las mismas
              reglas antes de confirmar o cambiar una reserva.
            </p>
          </div>
          <div className="service-engine-points">
            <div>
              <CalendarDays size={20} aria-hidden="true" />
              <strong>Disponibilidad y reglas</strong>
              <span>Horarios, zonas y preferencias configuradas.</span>
            </div>
            <div>
              <Table2 size={20} aria-hidden="true" />
              <strong>Mesas reales</strong>
              <span>Capacidad, asignación y combinaciones válidas.</span>
            </div>
            <div>
              <Check size={20} aria-hidden="true" />
              <strong>Cambios compartidos</strong>
              <span>Reservas y confirmaciones actualizadas en un único lugar.</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
