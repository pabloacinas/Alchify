import {
  ArrowUpRight,
  Building2,
  Check,
  Network,
  PlugZap,
} from "lucide-react";

const solutions = [
  {
    id: "caso-restaurante",
    icon: Building2,
    label: "Un restaurante",
    title: "Un sistema principal para toda la gestión.",
    description:
      "Centraliza llamadas, WhatsApp, reservas y mesas para que tu equipo trabaje desde un único lugar.",
    cta: "Quiero automatizar mi restaurante",
  },
  {
    id: "caso-grupos",
    icon: Network,
    label: "Grupos de restauración",
    title: "Cada local conserva su propia operativa.",
    description:
      "Gestiona diferentes establecimientos manteniendo la configuración, horarios y reglas de cada ubicación.",
    cta: "Tengo varios restaurantes",
  },
  {
    id: "caso-integracion",
    icon: PlugZap,
    label: "Software existente",
    title: "Automatiza sin sustituir tu herramienta.",
    description:
      "Estudiamos cómo conectar Alchify con tu sistema actual para añadir una capa de atención y automatización.",
    cta: "Consultar integración",
  },
] as const;

const plans = [
  {
    id: "plan-basic",
    name: "Basic",
    kicker: "Atención automatizada",
    description:
      "Alchify atiende y recoge la solicitud. Tu equipo mantiene la decisión final desde una bandeja sencilla.",
    features: [
      "Asistente de llamadas con IA",
      "Consultas habituales del restaurante",
      "Recogida de solicitudes de reserva",
      "Modificaciones y cancelaciones según configuración",
      "Acceso limitado a Alchify App",
      "Aceptar o rechazar manualmente",
      "Transferencia de llamadas",
      "Notificaciones y mensajería según configuración",
    ],
    cta: "Conocer Basic",
    recommended: false,
  },
  {
    id: "plan-complete",
    name: "Complete",
    kicker: "Automatización completa",
    description:
      "La reserva entra, Alchify comprueba la disponibilidad y la deja gestionada de principio a fin.",
    features: [
      "Todo lo incluido en Basic",
      "Asistente de llamadas y WhatsApp",
      "Alchify App completa",
      "Disponibilidad en tiempo real",
      "Gestión de zonas y mesas",
      "Asignación automática",
      "Modificaciones y cancelaciones",
      "Confirmaciones y gestión centralizada",
    ],
    cta: "Probar Alchify",
    recommended: true,
  },
  {
    id: "plan-integrated",
    name: "Integrated",
    kicker: "Para tu sistema actual",
    description:
      "Añade la atención automatizada de Alchify sin renunciar al software que ya utiliza tu restaurante o grupo.",
    features: [
      "Asistente de llamadas",
      "WhatsApp",
      "Automatización de atención",
      "Integración con el sistema existente",
      "Reservas, cambios y cancelaciones integradas",
      "Configuración personalizada",
      "Posibilidad multiestablecimiento",
      "Soporte de integración",
    ],
    cta: "Consultar integración",
    recommended: false,
  },
] as const;

export default function PlansSection() {
  return (
    <>
      <section id="soluciones" className="solutions-section use-cases-section">
        <div className="site-container">
          <span className="alchify-rule-label">Formas de usar Alchify</span>
          <div className="section-heading">
            <h2>Se adapta a cómo gestionas tus reservas.</h2>
            <p>
              Tanto si empiezas desde cero como si ya tienes un sistema, preparamos
              la configuración adecuada para tu operativa.
            </p>
          </div>
          <div className="solutions-grid use-cases-grid">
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

      <section id="planes" className="plans-section">
        <div className="site-container">
          <span className="alchify-rule-label">Planes</span>
          <div className="section-heading plans-heading">
            <h2>Elige cuánto quieres <em>automatizar.</em></h2>
            <p>
              Desde atender cada solicitud hasta gestionar automáticamente
              disponibilidad, reservas y mesas. Te ayudamos a elegir la opción
              adecuada sin publicar tarifas genéricas.
            </p>
          </div>

          <div className="plans-grid">
            {plans.map((plan) => (
              <article
                id={plan.id}
                key={plan.id}
                className={plan.recommended ? "plan-card plan-featured" : "plan-card"}
              >
                {plan.recommended && <span className="plan-badge">Recomendado</span>}
                <p className="eyebrow">{plan.kicker}</p>
                <h3>{plan.name}</h3>
                <p className="plan-description">{plan.description}</p>
                <div className="plan-divider" />
                <strong>Incluye</strong>
                <ul>
                  {plan.features.map((feature) => (
                    <li key={feature}><Check size={16} /> <span>{feature}</span></li>
                  ))}
                </ul>
                <a
                  href="#contacto"
                  className={plan.recommended ? "button button-orange" : "button plan-button"}
                >
                  {plan.cta} <ArrowUpRight size={17} />
                </a>
              </article>
            ))}
          </div>
          <p className="plans-note">
            La configuración final depende de la operativa de cada restaurante.
            Hablemos y te recomendamos la opción adecuada.
          </p>
        </div>
      </section>
    </>
  );
}
