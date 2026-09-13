import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarCheck,
  MessageCircle,
  PhoneCall,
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

        <div className="hero-main">
          <div className="hero-copy">
            <h1>
              Olvídate de
              <br />
              <em>gestionar</em>
              <br />
              las reservas.
            </h1>
          </div>

          <div className="hero-intro">
            <p>
              Alchify atiende las llamadas y WhatsApp de tu restaurante,
              responde a tus clientes y gestiona reservas, cambios y
              cancelaciones automáticamente. Tu equipo se centra en el
              servicio. Alchify se encarga del resto.
            </p>

            <div className="hero-buttons">
              <Link href="/#demostracion" className="button button-dark">
                Probar Alchify <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablar con nosotros <ArrowRight size={16} />
              </Link>
            </div>
            <p className="hero-risk">30 días sin riesgo · Sin permanencia</p>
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
