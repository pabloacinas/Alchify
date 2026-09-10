import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";

export default function Hero() {
  return (
    <section className="alchify-hero product-hero">
      <div className="site-container">
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Menos interrupciones. Más sala.</span>
        </div>
        <div className="hero-layout" style={{ gridTemplateColumns: "1fr" }}>
          <div className="hero-copy">
            <h1>
              Tu sala,
              <br />
              en buenas
              <br />
              <em>manos.</em>
            </h1>
            <p>
              Alchi atiende las llamadas. Tu equipo tiene las reservas, las
              mesas y cada detalle bajo control.
            </p>
            <div className="hero-buttons">
              <Link href="/#demostracion" className="button button-dark">
                Explorar la demo <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablemos de tu restaurante <ArrowRight size={16} />
              </Link>
            </div>
            <div className="hero-note">
              <span>Voz</span>
              <i>+</i>
              <span>Alchify App</span>
              <i>+</i>
              <span>WhatsApp</span>
            </div>
          </div>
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
