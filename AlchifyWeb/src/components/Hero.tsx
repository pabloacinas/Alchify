import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";

export default function Hero() {
  return (
    <section
      className="alchify-hero product-hero"
      style={{ minHeight: "calc(100svh - 88px)", display: "flex" }}
    >
      <div
        className="site-container"
        style={{
          width: "calc(100% - 80px)",
          maxWidth: "none",
          display: "flex",
          flexDirection: "column",
          flex: 1,
        }}
      >
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Tu teléfono atendido, incluso en pleno servicio.</span>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(0, 1.45fr) minmax(320px, 0.55fr)",
            gap: "clamp(48px, 7vw, 140px)",
            alignItems: "center",
            flex: 1,
            padding: "clamp(36px, 4.5vw, 64px) 0",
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
              alignSelf: "center",
            }}
          >
            <p
              style={{
                margin: 0,
                maxWidth: "470px",
                fontSize: "16px",
                lineHeight: 1.65,
              }}
            >
              Alchi atiende las llamadas y gestiona la reserva de principio a
              fin. Consulta disponibilidad, trabaja con tus mesas y deja cada
              gestión registrada en Alchify para que el equipo no tenga que
              interrumpir el servicio.
            </p>

            <div
              className="hero-buttons"
              style={{ marginTop: "28px", alignItems: "flex-start" }}
            >
              <Link href="/#demostracion" className="button button-dark">
                Ver cómo funciona <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablemos de tu restaurante <ArrowRight size={16} />
              </Link>
            </div>
          </div>
        </div>

        <div className="hero-bottom">
          <span>La llamada entra. Alchify se ocupa del resto.</span>
          <Link href="/asistente-llamadas">
            Conoce el asistente <ArrowUpRight size={16} />
          </Link>
        </div>
      </div>
    </section>
  );
}
