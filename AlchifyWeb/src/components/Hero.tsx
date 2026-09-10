import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";

export default function Hero() {
  return (
    <section className="alchify-hero product-hero">
      <div
        className="site-container"
        style={{ width: "calc(100% - 80px)", maxWidth: "none" }}
      >
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Menos interrupciones. Más sala.</span>
        </div>

        <div
          className="hero-layout"
          style={{
            display: "block",
            paddingTop: "clamp(48px, 6vw, 82px)",
            paddingBottom: "clamp(48px, 6vw, 76px)",
          }}
        >
          <div className="hero-copy" style={{ maxWidth: "1400px" }}>
            <h1
              style={{
                fontSize: "clamp(58px, 7vw, 112px)",
                lineHeight: 0.88,
                maxWidth: "1400px",
              }}
            >
              Tu restaurante
              <br />
              <em>nunca vuelve a perder</em>
              <br />
              una reserva al teléfono.
            </h1>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "minmax(280px, 620px) auto",
                alignItems: "end",
                gap: "clamp(32px, 7vw, 120px)",
                marginTop: "34px",
              }}
            >
              <p style={{ marginTop: 0, maxWidth: "620px" }}>
                Alchify atiende llamadas, gestiona disponibilidad y centraliza
                el trabajo de sala. Añade la aplicación completa y el chatbot
                de WhatsApp según las necesidades de tu restaurante.
              </p>

              <div className="hero-buttons" style={{ marginTop: 0 }}>
                <Link href="/#demostracion" className="button button-dark">
                  Explorar la demo <ArrowUpRight size={19} />
                </Link>
                <Link href="/#contacto" className="hero-text-link">
                  Hablemos de tu restaurante <ArrowRight size={16} />
                </Link>
              </div>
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
