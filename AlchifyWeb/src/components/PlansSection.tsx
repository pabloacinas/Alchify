"use client";

import type { CSSProperties } from "react";
import { useState } from "react";
import {
  ArrowUpRight,
  Building2,
  Check,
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

const minutePackages = [
  { amount: 500, price: 99 },
  { amount: 750, price: 119 },
  { amount: 1000, price: 139 },
  { amount: 1500, price: 179 },
  { amount: 2000, price: 219 },
  { amount: 3000, price: 299 },
] as const;

const whatsappPackages = Array.from({ length: 11 }, (_, index) => ({
  amount: 500 + index * 250,
  price: 20 + index * 5,
}));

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

const formatMoney = (value: number) =>
  new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "EUR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(value);

function PlanConfigurator({
  label,
  unit,
  packages,
  selectedIndex,
  overage,
  onChange,
}: {
  label: string;
  unit: string;
  packages: readonly { amount: number; price: number }[];
  selectedIndex: number;
  overage: string;
  onChange: (index: number) => void;
}) {
  const selected = packages[selectedIndex];
  const maxIndex = packages.length - 1;

  return (
    <div className="plan-config">
      <p className="plan-config-title">Configura tu consumo</p>
      <label className="plan-range">
        <span className="plan-range-heading">
          <span>{label}</span>
          <strong>{selected.amount.toLocaleString("es-ES")}</strong>
        </span>
        <input
          type="range"
          min={0}
          max={maxIndex}
          step={1}
          value={selectedIndex}
          aria-label={label}
          aria-valuetext={`${selected.amount.toLocaleString("es-ES")} ${unit}, ${formatMoney(selected.price)} al mes`}
          onChange={(event) => onChange(Number(event.target.value))}
          style={{ "--range-progress": `${(selectedIndex / maxIndex) * 100}%` } as CSSProperties}
        />
        <span className="plan-range-meta">
          <span>{packages[0].amount.toLocaleString("es-ES")} {unit}</span>
          <span>{packages[maxIndex].amount.toLocaleString("es-ES")} {unit}</span>
        </span>
      </label>
      <div className="plan-overage">
        <span>Exceso</span>
        <strong>{overage}</strong>
      </div>
    </div>
  );
}

export default function PlansSection() {
  const [minuteIndex, setMinuteIndex] = useState(0);
  const [whatsappIndex, setWhatsappIndex] = useState(0);
  const minutePackage = minutePackages[minuteIndex];
  const whatsappPackage = whatsappPackages[whatsappIndex];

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
                  {isAI && (
                    <PlanConfigurator
                      label="Minutos mensuales"
                      unit="min"
                      packages={minutePackages}
                      selectedIndex={minuteIndex}
                      overage="0,20 €/minuto"
                      onChange={setMinuteIndex}
                    />
                  )}
                  <div className="plan-divider" />
                  <strong>Incluye</strong>
                  <ul>
                    {features.map((feature) => (
                      <li key={feature}><Check size={16} aria-hidden="true" /> <span>{feature}</span></li>
                    ))}
                  </ul>
                  <a
                    href="#contacto"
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
              <a href="#contacto" className="button plan-button">
                Hablar con Alchify <ArrowUpRight size={17} />
              </a>
            </article>
          </div>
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
              <article className="addon-configurable">
                <MessageCircle size={24} aria-hidden="true" />
                <div>
                  <h4>WhatsApp IA</h4>
                  <p>Asistente de WhatsApp y confirmaciones automáticas.</p>
                  <p>{whatsappPackage.amount.toLocaleString("es-ES")} mensajes incluidos</p>
                </div>
                <strong aria-live="polite">{formatMoney(whatsappPackage.price)}/mes</strong>
                <PlanConfigurator
                  label="Mensajes de WhatsApp mensuales"
                  unit="mensajes"
                  packages={whatsappPackages}
                  selectedIndex={whatsappIndex}
                  overage="0,04 €/mensaje"
                  onChange={setWhatsappIndex}
                />
              </article>
              <article>
                <Phone size={24} aria-hidden="true" />
                <div>
                  <h4>SMS</h4>
                  <p>Confirmaciones de reservas por SMS.</p>
                  <p>100 SMS incluidos</p>
                  <p>Exceso: 0,10 €/mensaje</p>
                </div>
                <strong>12,99 €/mes</strong>
              </article>
            </div>
          </div>

        </div>
      </section>
    </>
  );
}
