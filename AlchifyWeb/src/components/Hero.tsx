import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";

export default function Hero() {
  return (
    <section
      className="alchify-hero product-hero"
      style={{ minHeight: "calc(100svh - 76px)", display: "flex" }}
    >
      <div
        style={{
          width: "100%",
          padding: "0 clamp(32px, 3.2vw, 56px)",
          boxSizing: "border-box",
          display: "flex",
          flexDirection: "column",
        }}
      >
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Reservas atendidas y gestionadas automáticamente.</span>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(0, 1.45fr) minmax(340px, 0.55fr)",
            gap: "clamp(56px, 7vw, 132px)",
            alignItems: "center",
            flex: 1,
            padding: "clamp(44px, 5vh, 68px) 0",
          }}
        >
          <div className="hero-copy" style={{ minWidth: 0 }}>
            <h1
              style={{
                fontSize: "clamp(58px, 5.7vw, 94px)",
                lineHeight: 0.91,
                maxWidth: "1080px",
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
              maxWidth: "470px",
              justifySelf: "end",
              width: "100%",
            }}
          >
            <p style={{ margin: 0, fontSize: "16px", lineHeight: 1.65 }}>
              Alchify automatiza la gestión de reservas desde que entra una
              llamada o un mensaje hasta que la mesa queda asignada y la
              confirmación enviada. Los asistentes con IA se ocupan de la
              operativa y tu equipo conserva el control desde la aplicación.
            </p>

            <div
              className="hero-buttons"
              style={{ marginTop: "28px", alignItems: "flex-start" }}
            >
              <Link href="/#producto" className="button button-dark">
                Ver cómo funciona <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablemos de tu restaurante <ArrowRight size={16} />
              </Link>
            </div>
          </div>
        </div>

        <div className="hero-bottom">
          <span>Todo queda gestionado. Tu equipo interviene cuando quiere.</span>
          <Link href="/#producto">
            Conoce Alchify <ArrowUpRight size={16} />
          </Link>
        </div>
      </div>
    </section>
  );
}
