import { ArrowUpRight, Building2, Network, PlugZap } from "lucide-react";

const solutions = [
  {
    id: "plan-basic",
    icon: Building2,
    label: "Un restaurante",
    title: "Un sistema principal para toda la gestión.",
    description:
      "Centraliza llamadas, WhatsApp, reservas y mesas para que tu equipo trabaje desde un único lugar.",
    cta: "Quiero automatizar mi restaurante",
  },
  {
    id: "plan-complete",
    icon: Network,
    label: "Grupos de restauración",
    title: "Cada local conserva su propia operativa.",
    description:
      "Gestiona diferentes establecimientos manteniendo la configuración, horarios y reglas de cada ubicación.",
    cta: "Tengo varios restaurantes",
  },
  {
    id: "plan-integrated",
    icon: PlugZap,
    label: "Software existente",
    title: "Automatiza sin sustituir tu herramienta.",
    description:
      "Estudiamos cómo conectar Alchify con tu sistema actual para añadir una capa de atención y automatización.",
    cta: "Consultar integración",
  },
] as const;

export default function PlansSection() {
  return (
    <section id="soluciones" className="solutions-section">
      <span id="planes" className="anchor-alias" aria-hidden="true" />
      <div className="site-container">
        <span className="alchify-rule-label">Formas de usar Alchify</span>
        <div className="section-heading">
          <h2>Se adapta a cómo gestionas tus reservas.</h2>
          <p>
            Tanto si empiezas desde cero como si ya tienes un sistema, preparamos
            la configuración adecuada para tu operativa.
          </p>
        </div>
        <div className="solutions-grid">
          {solutions.map(({ id, icon: Icon, label, title, description, cta }, index) => (
            <article id={id} key={id}>
              <div><span>0{index + 1}</span><Icon size={24} /></div>
              <p className="eyebrow">{label}</p>
              <h3>{title}</h3>
              <p>{description}</p>
              <a href="#contacto">{cta} <ArrowUpRight size={17} /></a>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
