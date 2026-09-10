import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  MessageCircle,
  PanelsTopLeft,
  PhoneCall,
} from "lucide-react";

const channels = [
  {
    icon: PhoneCall,
    number: "01",
    title: "Llamadas",
    detail: "Alchi atiende, consulta disponibilidad y gestiona la reserva.",
  },
  {
    icon: PanelsTopLeft,
    number: "02",
    title: "Alchify App",
    detail: "Agenda, mesas y reservas quedan centralizadas en un mismo sistema.",
  },
  {
    icon: MessageCircle,
    number: "03",
    title: "WhatsApp IA",
    detail: "El cliente también puede consultar y reservar por chat.",
  },
];

export default function Hero() {
  return (
    <section className="alchify-hero product-hero">
      <div className="site-container">
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Menos interrupciones. Más sala.</span>
        </div>

        <div className="hero-layout">
          <div className="hero-copy">
            <h1>
              Tu restaurante
              <br />
              <em>nunca vuelve a perder</em>
              <br />
              una reserva
              <br />
              al teléfono.
            </h1>
            <p>
              Alchify atiende llamadas, gestiona disponibilidad y centraliza el
              trabajo de sala. Añade la aplicación completa y el chatbot de
              WhatsApp según las necesidades de tu restaurante.
            </p>
            <div className="hero-buttons">
              <Link href="/#demostracion" className="button button-dark">
                Explorar la demo <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablemos de tu restaurante <ArrowRight size={16} />
              </Link>
            </div>
          </div>

          <aside className="hero-channels" aria-label="Canales de Alchify">
            <div className="hero-channels-header">
              <span className="eyebrow">Un sistema · tres canales</span>
              <span>Todo conectado</span>
            </div>
            <div className="hero-channels-list">
              {channels.map(({ icon: Icon, number, title, detail }) => (
                <div className="hero-channel" key={title}>
                  <span className="hero-channel-number">{number}</span>
                  <span className="hero-channel-icon" aria-hidden="true">
                    <Icon size={19} />
                  </span>
                  <div>
                    <strong>{title}</strong>
                    <p>{detail}</p>
                  </div>
                  <ArrowUpRight className="hero-channel-arrow" size={16} />
                </div>
              ))}
            </div>
            <p className="hero-channels-footer">
              Los tres canales trabajan sobre el mismo motor de reservas.
            </p>
          </aside>
        </div>

        <div className="hero-bottom">
          <span>Diseñado alrededor del servicio.</span>
          <Link href="/aplicacion">
            Conoce Alchify App <ArrowUpRight size={16} />
          </Link>
        </div>
      </div>
    </section>
  );
}
