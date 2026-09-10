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
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(0, 1.45fr) minmax(320px, 0.55fr)",
            gap: "clamp(48px, 7vw, 140px)",
            alignItems: "center",
            padding: "clamp(52px, 6vw, 88px) 0",
          }}
        >
          <div className="hero-copy" style={{ minWidth: 0 }}>
            <h1
              style={{
                fontSize: "clamp(54px, 6vw, 96px)",
                lineHeight: 0.9,
                maxWidth: "1120px",
              }}
            >
              Tu restaurante
              <br />
              <em>nunca vuelve a perder</em>
              <br />
              una reserva al teléfono.
            </h1>
          </div>

          <div
            style={{
              borderTop: "1px solid #11100f",
              paddingTop: "24px",
              alignSelf: "end",
              marginBottom: "8px",
            }}
          >
            <p
              style={{
                margin: 0,
                maxWidth: "460px",
                fontSize: "16px",
                lineHeight: 1.65,
              }}
            >
              Alchify atiende llamadas, gestiona disponibilidad y centraliza el
              trabajo de sala. Añade la aplicación completa y el chatbot de
              WhatsApp según las necesidades de tu restaurante.
            </p>

            <div
              className="hero-buttons"
              style={{ marginTop: "28px", alignItems: "flex-start" }}
            >
              <Link href="/#demostracion" className="button button-dark">
                Explorar la demo <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablemos de tu restaurante <ArrowRight size={16} />
              </Link>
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
