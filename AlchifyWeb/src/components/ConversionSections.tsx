import DemoLink from "./DemoLink";
import ProductJourney from "./ProductJourney";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  CalendarCheck,
  CalendarX2,
  Check,
  Clock3,
  MessageCircle,
  PhoneCall,
  PhoneForwarded,
  Users,
  Utensils,
  X,
} from "lucide-react";

const problemItems = [
  ["Llamadas sin responder", "Tu equipo no siempre puede dejar lo que está haciendo para coger el teléfono.", PhoneCall],
  ["Interrupciones constantes", "Cada reserva, modificación o pregunta interrumpe al personal durante el servicio.", Utensils],
  ["Reservas manuales", "Apuntar, comprobar y reorganizar reservas lleva tiempo y aumenta las posibilidades de error.", CalendarCheck],
  ["Mensajes acumulados", "WhatsApp añade otro canal que alguien tiene que revisar y responder.", MessageCircle],
] as const;

export function ProblemSection() {
  return (
    <section id="problema" className="conversion-section problem-conversion product-problem">
      <div className="site-container">
        <span className="alchify-rule-label">El problema</span>
        <div className="section-heading">
          <h2>Tus clientes llaman justo cuando menos tiempo tienes.</h2>
          <p>
            Durante un servicio, el teléfono compite con mesas que atender,
            platos que sacar y clientes que ya están en el restaurante. Una
            llamada que no se contesta puede ser una reserva que no vuelve.
          </p>
        </div>
        <div className="product-problem-layout">
          <div className="product-problem-graphic" aria-hidden="true">
            <div className="product-problem-graphic-head"><span>En pleno servicio</span><span>22:14</span></div>
            <div className="product-problem-call"><PhoneCall size={35} strokeWidth={1.7} /></div>
            <strong>Una llamada.<br />La sala en marcha.</strong>
            <div className="product-problem-graphic-foot"><span>Cliente esperando respuesta</span><span>···</span></div>
          </div>
          <div className="product-problem-list">
            {problemItems.map(([title, detail, Icon], index) => (
              <article key={title}>
                <span className="product-problem-index">0{index + 1}</span>
                <div><h3>{title}</h3><p>{detail}</p></div>
                <Icon size={23} strokeWidth={1.6} aria-hidden="true" />
              </article>
            ))}
          </div>
        </div>
        <p className="conversion-closing">
          Alchify AI convierte la gestión de llamadas y reservas en un proceso automático.
          <ArrowDown size={19} />
        </p>
      </div>
    </section>
  );
}

export function ProcessSection() {
  return (
    <section id="como-funciona" className="conversion-section process-conversion product-process">
      <div className="site-container">
        <span className="alchify-rule-label">Cómo funciona</span>
        <div className="section-heading">
          <h2>De una conversación a una reserva gestionada. Automáticamente.</h2>
          <p>
            Alchify AI entiende lo que necesita el cliente y actúa dentro del
            sistema de reservas del restaurante. El canal de WhatsApp se añade
            como complemento independiente.
          </p>
        </div>
        <ProductJourney />
        <p className="conversion-closing">
          Sin llamadas pendientes. Sin copiar datos de un sitio a otro. Sin
          obligar al personal a intervenir en cada reserva.
        </p>
      </div>
    </section>
  );
}

const situations = [
  ["Reserva nueva", "“¿Tenéis mesa para seis hoy a las diez?”", "Consulta la disponibilidad real y, si no hay sitio, puede ofrecer horarios alternativos.", CalendarCheck],
  ["Llegar tarde", "“Vamos a llegar media hora más tarde.”", "Localiza la reserva, comprueba si el cambio es posible y la actualiza.", Clock3],
  ["Cancelación", "“Quiero cancelar la reserva de mañana.”", "Identifica la reserva correcta y procesa la cancelación según las reglas del restaurante.", CalendarX2],
  ["Consulta", "“¿Tenéis opciones sin gluten?”", "Responde con la información configurada sobre carta, alérgenos y servicios.", Utensils],
  ["Grupo grande", "“Somos catorce para una cena de empresa.”", "Recopila los datos y sigue el flujo definido para grupos o reservas especiales.", Users],
  ["Hablar con alguien", "“Quiero hablar con alguien.”", "Cuando hace falta una persona, puede transferir la llamada al equipo.", PhoneForwarded],
] as const;

export function RealSituationsSection() {
  return (
    <section id="situaciones" className="conversion-section situations-conversion">
      <div className="site-container">
        <span className="alchify-rule-label">Situaciones reales</span>
        <div className="section-heading">
          <h2>Lo que tus clientes ya preguntan cada día.</h2>
          <p>
            Tus clientes siguen hablando de forma natural. Lo que cambia es todo
            el trabajo que ocurre después.
          </p>
        </div>
        <div className="situations-grid">
          {situations.map(([label, quote, answer, Icon], index) => (
            <article key={quote}>
              <div className="situation-top"><span>{String(index + 1).padStart(2, "0")}</span><span><Icon size={15} /> {label}</span></div>
              <div className="conversation-bubble customer-bubble"><small>Cliente</small><h3>{quote}</h3></div>
              <div className="conversation-bubble alchify-bubble"><small>Alchify</small><p>{answer}</p></div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

export function CurrentNumberSection() {
  return (
    <section id="numero-actual" className="conversion-section number-conversion">
      <div className="site-container number-layout">
        <div>
          <span className="alchify-rule-label">Un número para tus reservas</span>
          <h2>Alchify atiende desde un número de reservas independiente.</h2>
          <p>
            Al contratar Alchify AI, dispones de un número específico gestionado
            mediante Twilio. Solo tienes que publicarlo como teléfono de reservas
            en tu web, Google Maps y los canales donde te encuentran tus clientes.
          </p>
          <p>
            Tu línea original no se modifica. Si un cliente necesita hablar con
            alguien, Alchify transfiere la conversación al restaurante de forma
            natural, sin menús ni tener que pulsar ninguna tecla. Si cancelas el
            servicio, basta con volver a publicar tu número habitual.
          </p>
          <DemoLink demo="llamada" className="service-link">
            Escuchar una llamada <ArrowUpRight size={19} />
          </DemoLink>
        </div>
        <div className="number-flow number-flow-v2" aria-label="Flujo de una llamada">
          <span><PhoneCall /> Número de reservas Alchify</span>
          <ArrowRight />
          <span><CalendarCheck /> Alchify gestiona</span>
          <ArrowRight />
          <span><PhoneForwarded /> Transferencia natural, si hace falta</span>
        </div>
      </div>
    </section>
  );
}

const onboarding = [
  ["Configuramos tu operativa", "Horarios, servicios, zonas, mesas, disponibilidad y reglas de reserva."],
  ["Preparamos la información", "Carta, alérgenos, preguntas frecuentes y datos útiles para tus clientes."],
  ["Ajustamos las conversaciones", "El asistente responde de acuerdo con la forma de trabajar de tu restaurante."],
  ["Probamos antes de activarlo", "Revisamos contigo los principales casos antes de atender clientes reales."],
] as const;

export function OnboardingSection() {
  return (
    <section id="puesta-en-marcha" className="conversion-section onboarding-conversion">
      <div className="site-container">
        <span className="alchify-rule-label">Puesta en marcha</span>
        <div className="section-heading">
          <h2>No te damos una herramienta y te dejamos solo.</h2>
          <p>
            Nos encargamos contigo de preparar Alchify. El objetivo no es que
            aprendas a configurarlo: es que Alchify aprenda cómo funciona tu
            restaurante.
          </p>
        </div>
        <div className="onboarding-grid onboarding-timeline">
          {onboarding.map(([title, detail], index) => (
            <article key={title}><span><Check size={14} /> 0{index + 1}</span><h3>{title}</h3><p>{detail}</p></article>
          ))}
        </div>
        <a href="#contacto" className="button button-dark">
          Quiero verlo en mi restaurante <ArrowUpRight size={18} />
        </a>
      </div>
    </section>
  );
}

export function GuaranteeSection() {
  return (
    <section id="garantia" className="guarantee-section">
      <div className="site-container guarantee-layout">
        <div className="guarantee-mark" aria-hidden="true">
          <strong>30</strong><span>días</span>
        </div>
        <div>
          <span className="eyebrow">Garantía sin riesgo</span>
          <h2>30 días para probar Alchify en tu restaurante.</h2>
          <p>
            Prueba Alchify durante tus primeros 30 días. Si decides que no es
            para tu restaurante, puedes cancelar y solicitar la devolución del
            importe.
          </p>
          <div className="guarantee-points">
            <span><Check size={17} /> 30 días sin riesgo</span>
            <span><X size={17} /> Sin permanencia</span>
            <span><Users size={17} /> Puesta en marcha acompañada</span>
          </div>
          <a href="#contacto" className="button button-dark">
            Probar Alchify durante 30 días <ArrowUpRight size={18} />
          </a>
          <small>
            Garantía válida durante los primeros 30 días del servicio. Sujeta a
            las condiciones de contratación.
          </small>
        </div>
      </div>
    </section>
  );
}
