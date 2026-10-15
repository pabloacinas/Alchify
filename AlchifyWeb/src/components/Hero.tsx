import Link from "next/link";
import { SHOW_PUBLIC_COMMERCIAL_INFO } from "@/lib/public-commercial";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarCheck,
  Check,
  Clock3,
  MessageCircle,
  PhoneCall,
  Sparkles,
  Table2,
  Utensils,
} from "lucide-react";

export default function Hero() {
  return (
    <section className="alchify-hero product-hero" id="inicio">
      <div className="hero-shell">
        <div className="hero-overline">
          <span>Gestión automatizada de reservas</span>
          <span>Llamadas · WhatsApp · Reservas · Mesas</span>
        </div>

        <div className="hero-main hero-v2-layout">
          <div className="hero-copy hero-v2-copy">
            <h1>
              Olvídate de
              <br />
              gestionar las
              <br />
              <em>reservas.</em>
            </h1>
            <p>
              Alchify AI atiende las llamadas de tu restaurante y gestiona
              las reservas automáticamente. Con Alchify App tienes toda la
              gestión en un único lugar. Añade WhatsApp AI y confirmaciones
              por SMS cuando los necesites.
            </p>

            <div className="hero-buttons hero-v2-buttons">
              <Link href="/#demostracion" className="button button-dark">
                Probar Alchify <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablar con nosotros <ArrowRight size={16} />
              </Link>
            </div>
            {SHOW_PUBLIC_COMMERCIAL_INFO && <p className="hero-risk">30 días sin riesgo · Sin permanencia</p>}
          </div>

          <div className="hero-flow" aria-label="Alchify gestiona una reserva completa">
            <div className="hero-flow-toolbar">
              <span><Sparkles size={14} /> Gestión en directo</span>
              <span className="live-dot">Sistema activo</span>
            </div>

            <div className="hero-flow-stage">
              <article className="flow-card flow-card-call">
                <div className="flow-icon"><PhoneCall size={18} /></div>
                <div>
                  <span>Cliente · llamada entrante</span>
                  <strong>“Mesa para 6 hoy a las 22:00”</strong>
                </div>
                <div className="voice-bars" aria-hidden="true">
                  <i /><i /><i /><i /><i />
                </div>
              </article>

              <div className="flow-connector"><span>Alchify entiende y actúa</span></div>

              <article className="flow-card flow-card-engine">
                <div className="engine-orbit" aria-hidden="true"><Sparkles size={20} /></div>
                <div>
                  <span>Motor de reservas</span>
                  <strong>Comprobando disponibilidad</strong>
                  <small><Clock3 size={13} /> 22:00 · 6 personas · Interior</small>
                </div>
                <div className="flow-progress" aria-hidden="true"><i /></div>
              </article>

              <div className="flow-outcome-grid">
                <article className="flow-card flow-card-confirmed">
                  <div className="flow-icon success"><Check size={18} /></div>
                  <div><span>Reserva confirmada</span><strong>Hoy · 22:00</strong></div>
                </article>
                <article className="flow-card flow-card-table">
                  <div className="flow-icon"><Table2 size={18} /></div>
                  <div><span>Mesa asignada</span><strong>M12 + M13</strong></div>
                </article>
                <article className="flow-card flow-card-message">
                  <div className="flow-icon"><MessageCircle size={18} /></div>
                  <div><span>Confirmación enviada</span><strong>Cliente informado</strong></div>
                </article>
              </div>
            </div>
          </div>
        </div>

        <div className="hero-bottom hero-capabilities" aria-label="Capacidades principales">
          <span><PhoneCall size={15} /> Llamadas con IA</span>
          <span><MessageCircle size={15} /> WhatsApp</span>
          <span><CalendarCheck size={15} /> Reservas automáticas</span>
          <span><Utensils size={15} /> Gestión de mesas</span>
        </div>
      </div>
    </section>
  );
}
