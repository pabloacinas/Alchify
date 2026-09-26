import Link from "next/link";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import Navbar from "./Navbar";
import FinalCta from "./FinalCta";
export default function ServicePage({
  eyebrow,
  title,
  description,
  children,
  features,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children: React.ReactNode;
  features: { title: string; body: string }[];
}) {
  return (
    <>
      <Navbar />
      <main>
        <section className="service-page-hero" id="inicio">
          <div className="site-container">
            <Link href="/#servicios" className="back-link">
              <ArrowLeft size={15} /> Todos los servicios
            </Link>
            <div className="eyebrow">{eyebrow}</div>
            <div className="section-heading">
              <h1>{title}</h1>
              <div>
                <p>{description}</p>
                <a href="#explorar" className="button button-dark">
                  Explorar la demo <ArrowUpRight size={18} />
                </a>
              </div>
            </div>
          </div>
        </section>
        <div className="service-page-demo site-container" id="explorar">
          {children}
        </div>
        <section className="service-feature-section">
          <div className="site-container">
            <span className="alchify-rule-label">En el día a día</span>
            <div className="service-feature-grid">
              {features.map((f, i) => (
                <article key={f.title}>
                  <span className="feature-number">0{i + 1}</span>
                  <h2>{f.title}</h2>
                  <p>{f.body}</p>
                </article>
              ))}
            </div>
            <div className="service-page-cta">
              <h2>
                Vamos a verlo
                <br />
                en tu restaurante.
              </h2>
              <Link href="/#contacto" className="button button-orange">
                Solicitar propuesta <ArrowUpRight size={18} />
              </Link>
            </div>
          </div>
        </section>
      </main>
      <FinalCta />
    </>
  );
}
