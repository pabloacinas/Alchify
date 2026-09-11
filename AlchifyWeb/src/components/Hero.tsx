import Link from "next/link";
import { ArrowRight, ArrowUpRight } from "lucide-react";

export default function Hero() {
  return (
    <section className="alchify-hero product-hero">
      <div className="hero-shell">
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Reservas atendidas y gestionadas automáticamente.</span>
        </div>

        <div className="hero-main">
          <div className="hero-copy">
            <h1>
              Tu restaurante
              <br />
              <em>nunca vuelve a perder</em>
              <br />
              una reserva al teléfono.
            </h1>
          </div>

          <div className="hero-intro">
            <p>
              Alchify automatiza la gestión de reservas desde que entra una
              llamada o un mensaje hasta que la mesa queda asignada y la
              confirmación enviada. Los asistentes con IA se ocupan de la
              operativa y tu equipo conserva el control desde la aplicación.
            </p>

            <div className="hero-buttons">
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
