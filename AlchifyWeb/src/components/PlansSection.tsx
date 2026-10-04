"use client";

import { formatMoney, getMinutePackage, getSmsPackage, getWhatsappPackage, smsPackages, whatsappPackages } from "@/lib/pricing";
import ConsumptionFields from "./ConsumptionFields";
import { usePlanSelection } from "./PlanSelectionProvider";
import {
  ArrowUpRight,
  Building2,
  Check,
  ChevronDown,
  MessageCircle,
  Network,
  Phone,
  PlugZap,
} from "lucide-react";

const solutions = [
  {
    id: "caso-restaurante",
    icon: Building2,
    label: "Un restaurante",
    title: "Un sistema principal para toda la gestión.",
    description:
      "Gestiona reservas y mesas desde Alchify App, automatiza las llamadas con Alchify AI y añade los canales que necesites.",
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
    id: "plan-app",
    name: "Alchify App",
    kicker: "Gestión de reservas",
    description:
      "Gestiona las reservas, la disponibilidad y las mesas de tu restaurante desde un único lugar.",
    basePrice: 49,
    features: [
      "Aplicación web/Android",
      "Agenda completa de reservas",
      "Gestión de disponibilidad, zonas y mesas",
      "Creación, modificación y cancelación manual de reservas",
      "Plano de mesas interactivo",
      "Informes y estadísticas",
      "Reservas online desde la web del restaurante",
    ],
    cta: "Elegir Alchify App",
    recommended: false,
  },
  {
    id: "plan-ai",
    name: "Alchify AI",
    kicker: "Automatización completa",
    description:
      "Alchify atiende tus llamadas y gestiona las reservas automáticamente, mientras tu equipo se ocupa del restaurante.",
    basePrice: 99,
    features: [
      "Todas las funciones de Alchify App",
      "1 número de reservas incluido",
      "Atención de llamadas con IA",
      "Personalización total del asistente de llamadas",
      "Respuestas sobre carta, menú del día, horarios, alérgenos e información del restaurante",
      "Comprobación de disponibilidad en tiempo real",
      "Gestión automática de reservas",
      "Gestión automática de zonas y asignación de mesas",
      "Combinaciones de mesas automáticas",
      "Transferencia de llamadas al restaurante",
    ],
    cta: "Elegir Alchify AI",
    recommended: true,
  },
] as const;

const enterprise = {
  id: "plan-enterprise",
  name: "Enterprise",
  kicker: "A medida",
  description:
    "Una configuración adaptada a grupos, integraciones y operativas con necesidades específicas.",
  features: [
    "Todas las funciones de Alchify AI",
    "Minutos y volúmenes personalizados",
    "Gestión multiestablecimiento",
    "Integración con software externo cuando sea viable",
    "Desarrollo de integraciones específicas",
    "Configuración adaptada a la operativa",
    "Soporte personalizado",
  ],
} as const;

export default function PlansSection() {
  const { selection, setSelection } = usePlanSelection();
  const minutePackage = getMinutePackage(selection);
  const whatsappPackage = getWhatsappPackage(selection) ?? whatsappPackages[0];
  const smsPackage = getSmsPackage(selection) ?? smsPackages[0];

  return (
    <>
      <section id="soluciones" className="solutions-section use-cases-section">
        <div className="site-container">
          <span className="alchify-rule-label">Nos adaptamos a ti</span>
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
              Gestiona con Alchify App, automatiza con Alchify AI o prepara una
              configuración a medida con Enterprise.
            </p>
          </div>

          <div className="plans-grid">
            {plans.map((plan) => {
              const isAI = plan.id === "plan-ai";
              const price = isAI ? minutePackage.price : plan.basePrice;
              const features = isAI
                ? [plan.features[0], `${minutePackage.amount.toLocaleString("es-ES")} minutos de asistente telefónico IA`, ...plan.features.slice(1)]
                : plan.features;

              return (
                <article
                  id={plan.id}
                  key={plan.id}
                  className={plan.recommended ? "plan-card plan-featured" : "plan-card"}
                >
                  {plan.recommended && <span className="plan-badge">Recomendado</span>}
                  <p className="eyebrow">{plan.kicker}</p>
                  <h3>{plan.name}</h3>
                  <div className="plan-price" aria-live="polite">
                    <strong>{formatMoney(price)}</strong><span>/mes</span>
                  </div>
                  <p className="plan-description">{plan.description}</p>
                  {isAI && <p className="plan-consumption-note">Exceso: 0,15 €/minuto</p>}
                  <div className="plan-divider" />
                  <strong>Incluye</strong>
                  <ul>
                    {features.map((feature) => (
                      <li key={feature}><Check size={16} aria-hidden="true" /> <span>{feature}</span></li>
                    ))}
                  </ul>
                  <a
                    href="#contacto"
                    onClick={() => setSelection((current) => ({ ...current, plan: isAI ? "ai" : "app" }))}
                    className={plan.recommended ? "button button-orange" : "button plan-button"}
                  >
                    {plan.cta} <ArrowUpRight size={17} />
                  </a>
                </article>
              );
            })}

            <article id={enterprise.id} className="plan-card plan-enterprise">
              <p className="eyebrow">{enterprise.kicker}</p>
              <h3>{enterprise.name}</h3>
              <div className="plan-price plan-price-custom"><strong>Precio personalizado</strong></div>
              <p className="plan-description">{enterprise.description}</p>
              <div className="plan-divider" />
              <strong>Incluye</strong>
              <ul>
                {enterprise.features.map((feature) => (
                  <li key={feature}><Check size={16} aria-hidden="true" /> <span>{feature}</span></li>
                ))}
              </ul>
              <a href="#contacto" className="button plan-button" onClick={() => setSelection((current) => ({ ...current, plan: "enterprise" }))}>
                Hablar con Alchify <ArrowUpRight size={17} />
              </a>
            </article>
          </div>
          <details className="consumption-packages">
            <summary>
              <span>¿Necesitas más minutos o mensajes? <strong>Ver paquetes</strong></span>
              <ChevronDown size={20} aria-hidden="true" />
            </summary>
            <div className="consumption-packages-body">
              <p>Configura los minutos de Alchify AI y añade WhatsApp AI o SMS a tu plan.</p>
              <ConsumptionFields prefix="packages" showVoice />
              <a href="#contacto" className="service-link">Solicitar esta configuración <ArrowUpRight size={17} /></a>
            </div>
          </details>

          <div className="plan-extras">
            <article className="phone-extra">
              <Phone size={25} aria-hidden="true" />
              <div>
                <span className="eyebrow">Números adicionales</span>
                <h3>+12,99 €/mes por número adicional</h3>
                <p>
                  Los números adicionales no añaden minutos extra: todos consumen
                  de la bolsa de minutos contratada en el plan.
                </p>
              </div>
            </article>
            <div className="addons-heading">
              <div>
                <span className="eyebrow">Complementos</span>
                <h3>Añade solo los canales que necesitas.</h3>
              </div>
              <p>Añade el asistente de WhatsApp y las confirmaciones por SMS a Alchify App o Alchify AI.</p>
            </div>
            <div className="addons-grid">
              <article>
                <MessageCircle size={24} aria-hidden="true" />
                <div>
                  <h4>WhatsApp AI</h4>
                  <p>Asistente de WhatsApp y confirmaciones automáticas.</p>
                  <p>{whatsappPackage.amount.toLocaleString("es-ES")} mensajes incluidos</p>
                  <p>Exceso: 0,04 €/mensaje</p>
                </div>
                <strong aria-live="polite">{formatMoney(whatsappPackage.price)}/mes</strong>
              </article>
              <article>
                <Phone size={24} aria-hidden="true" />
                <div>
                  <h4>SMS</h4>
                  <p>Confirmaciones de reservas por SMS.</p>
                  <p>{smsPackage.amount.toLocaleString("es-ES")} SMS incluidos</p>
                  <p>Exceso: 0,10 €/mensaje</p>
                </div>
                <strong aria-live="polite">{formatMoney(smsPackage.price)}/mes</strong>
              </article>
            </div>
          </div>

        </div>
      </section>
    </>
  );
}
