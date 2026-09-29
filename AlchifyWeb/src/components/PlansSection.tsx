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

// Keep commercial figures and configurators available for a later launch.
const showCommercialDetails = false;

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

const minuteExtensions = [
  { amount: 0, price: 0 },
  { amount: 100, price: 24.99 },
  { amount: 200, price: 44.99 },
  { amount: 500, price: 99.99 },
  { amount: 1000, price: 179.99 },
] as const;

const whatsappExtensions = [
  { amount: 0, price: 0 },
  { amount: 100, price: 9.99 },
  { amount: 200, price: 17.99 },
  { amount: 500, price: 39.99 },
  { amount: 1000, price: 69.99 },
] as const;

const plans = [
  {
    id: "plan-basic",
    name: "Basic",
    kicker: "Atención automatizada",
    description:
      "Alchify atiende y recoge la solicitud. Tu equipo mantiene la decisión final desde una bandeja sencilla.",
    basePrice: 59.99,
    baseMinutes: 100,
    baseWhatsapp: 50,
    features: [
      "100 min/mes",
      "50 confirmaciones y avisos por WhatsApp",
      "1 número incluido",
      "Asistente de llamadas con IA",
      "27 voces naturales",
      "Respuestas sobre carta, horarios y restaurante",
      "Recogida de nuevas reservas",
      "Transferencia de llamadas al restaurante",
      "Confirmaciones y avisos por WhatsApp",
      "Configuración del agente de voz",
      "Acceso limitado a Alchify App",
      "Bandeja de notificaciones",
      "Aceptar o rechazar reservas manualmente",
      "Soporte con prioridad mínima",
    ],
    cta: "Elegir Basic",
    recommended: false,
  },
  {
    id: "plan-complete",
    name: "Complete",
    kicker: "Automatización completa",
    description:
      "La reserva entra, Alchify comprueba la disponibilidad y la deja gestionada de principio a fin.",
    basePrice: 119.99,
    baseMinutes: 200,
    baseWhatsapp: 100,
    features: [
      "200 min/mes",
      "100 confirmaciones y avisos por WhatsApp",
      "2 números incluidos",
      "Asistente de llamadas con IA",
      "27 voces naturales",
      "Respuestas sobre carta, horarios y restaurante",
      "Recogida de nuevas reservas",
      "Transferencia de llamadas al restaurante",
      "Confirmaciones y avisos por WhatsApp",
      "Configuración del agente de voz",
      "Acceso completo a Alchify App",
      "Bandeja de notificaciones",
      "Aceptar o rechazar reservas manualmente: configurable",
      "Comprobación de disponibilidad en tiempo real",
      "Confirmación automática de reservas",
      "Gestión de zonas",
      "Gestión de mesas",
      "Plano de mesas",
      "Asignación automática de mesas",
      "Modificación automática de reservas",
      "Cancelación automática de reservas",
      "Agenda completa de reservas",
      "Automatización completa del proceso",
      "Analítica y métricas",
      "Multiestablecimiento",
      "Soporte prioritario",
    ],
    cta: "Elegir Complete",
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
    "Minutos personalizados",
    "WhatsApp personalizado",
    "Hasta 5 números incluidos",
    "Todas las funciones de Complete",
    "Aceptar o rechazar reservas manualmente: configurable",
    "Analítica y métricas",
    "Plano de mesas",
    "Multiestablecimiento",
    "Integración con software externo",
    "Desarrollo de integraciones específicas",
    "Configuración personalizada",
    "Volúmenes personalizados",
    "Soporte personalizado",
  ],
} as const;

const formatMoney = (value: number) =>
  new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "EUR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);

type PlanSelection = { minutes: number; whatsapp: number };

function PlanConfigurator({
  baseMinutes,
  baseWhatsapp,
  selection,
  onChange,
}: {
  baseMinutes: number;
  baseWhatsapp: number;
  selection: PlanSelection;
  onChange: (selection: PlanSelection) => void;
}) {
  const controls = [
    {
      id: "minutes" as const,
      label: "Minutos mensuales",
      value: baseMinutes + minuteExtensions[selection.minutes].amount,
      extension: minuteExtensions[selection.minutes],
      index: selection.minutes,
      unit: "min",
    },
    {
      id: "whatsapp" as const,
      label: "Confirmaciones y avisos por WhatsApp",
      value: baseWhatsapp + whatsappExtensions[selection.whatsapp].amount,
      extension: whatsappExtensions[selection.whatsapp],
      index: selection.whatsapp,
      unit: "mensajes",
    },
  ];

  return (
    <div className="plan-config">
      <p className="plan-config-title">Configura tu consumo</p>
      {controls.map((control) => (
        <label className="plan-range" key={control.id}>
          <span className="plan-range-heading">
            <span>{control.label}</span>
            <strong>{control.value.toLocaleString("es-ES")}</strong>
          </span>
          <input
            type="range"
            min={0}
            max={4}
            step={1}
            value={control.index}
            aria-label={control.label}
            aria-valuetext={`${control.value.toLocaleString("es-ES")} ${control.unit}`}
            onChange={(event) => onChange({ ...selection, [control.id]: Number(event.target.value) })}
            style={{ "--range-progress": `${control.index * 25}%` } as CSSProperties}
          />
          <span className="plan-range-meta">
            <span>{control.index === 0 ? "Base" : `+${control.extension.amount.toLocaleString("es-ES")} ${control.unit}`}</span>
            <span>{control.extension.price ? `+${formatMoney(control.extension.price)}/mes` : "Incluido"}</span>
          </span>
        </label>
      ))}
      <div className="plan-overage">
        <span>Fuera del paquete</span>
        <strong>0,40 €/min · 0,15 €/mensaje</strong>
      </div>
    </div>
  );
}

export default function PlansSection() {
  const [selections, setSelections] = useState<Record<"Basic" | "Complete", PlanSelection>>({
    Basic: { minutes: 0, whatsapp: 0 },
    Complete: { minutes: 0, whatsapp: 0 },
  });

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
              Tres planes para adaptar la atención y las reservas a tu restaurante.
              Cuéntanos qué necesitas y te prepararemos una propuesta.
            </p>
          </div>

          <div className="plans-grid">
            {plans.map((plan) => {
              const selection = selections[plan.name];
              const price = plan.basePrice + minuteExtensions[selection.minutes].price + whatsappExtensions[selection.whatsapp].price;

              return (
                <article
                  id={plan.id}
                  key={plan.id}
                  className={plan.recommended ? "plan-card plan-featured" : "plan-card"}
                >
                  {plan.recommended && <span className="plan-badge">Recomendado</span>}
                  <p className="eyebrow">{plan.kicker}</p>
                  <h3>{plan.name}</h3>
                  {showCommercialDetails && (
                    <div className="plan-price" aria-live="polite">
                      <strong>{formatMoney(price)}</strong><span>/mes</span>
                    </div>
                  )}
                  <p className="plan-description">{plan.description}</p>
                  {showCommercialDetails && (
                    <PlanConfigurator
                      baseMinutes={plan.baseMinutes}
                      baseWhatsapp={plan.baseWhatsapp}
                      selection={selection}
                      onChange={(nextSelection) => setSelections((current) => ({
                        ...current,
                        [plan.name]: nextSelection,
                      }))}
                    />
                  )}
                  <div className="plan-divider" />
                  <strong>Incluye</strong>
                  <ul>
                    {plan.features.filter((feature) =>
                      showCommercialDetails || !/^\d+ (?:min\/mes|confirmaciones y avisos por WhatsApp)$/.test(feature)
                    ).map((feature) => (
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
              {showCommercialDetails && (
                <div className="plan-price plan-price-custom"><strong>Precio personalizado</strong></div>
              )}
              <p className="plan-description">{enterprise.description}</p>
              <div className="plan-enterprise-callout">
                Configuramos capacidad, integraciones y soporte según tu operativa.
              </div>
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
            {showCommercialDetails && (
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
            )}

            <div className="addons-heading">
              <div>
                <span className="eyebrow">Complementos</span>
                <h3>Añade solo los canales que necesitas.</h3>
              </div>
              <p>Se contratan por separado y pueden combinarse con tu plan.</p>
            </div>
            <div className="addons-grid">
              <article>
                <MessageCircle size={24} aria-hidden="true" />
                <div><h4>Chatbot de WhatsApp</h4>{showCommercialDetails && <p>200 mensajes incluidos</p>}</div>
                {showCommercialDetails && <strong>desde 29,99 €/mes</strong>}
              </article>
              <article>
                <Phone size={24} aria-hidden="true" />
                <div><h4>SMS</h4>{showCommercialDetails && <p>100 SMS incluidos</p>}</div>
                {showCommercialDetails && <strong>desde 19,99 €/mes</strong>}
              </article>
            </div>
          </div>

          {showCommercialDetails && <div className="plans-terms">
            <strong>Condiciones</strong>
            <ul>
              <li>Los minutos y mensajes adicionales se facturan según la configuración contratada.</li>
              <li>Los números adicionales tienen un coste de 12,99 €/mes por número.</li>
              <li>Los números adicionales comparten la bolsa de minutos del plan.</li>
              <li>El plan Enterprise puede incluir un coste de implantación, definido en función de la integración y necesidades del cliente.</li>
            </ul>
          </div>}
        </div>
      </section>
    </>
  );
}
