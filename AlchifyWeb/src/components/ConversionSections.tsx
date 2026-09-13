import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  CalendarCheck,
  Check,
  Database,
  KeyRound,
  LockKeyhole,
  MessageCircle,
  PhoneCall,
  PhoneForwarded,
  RefreshCw,
  ShieldCheck,
  Table2,
  Users,
  Utensils,
} from "lucide-react";

const problemItems = [
  ["Llamadas sin responder", "Tu equipo no siempre puede dejar lo que está haciendo para coger el teléfono.", PhoneCall],
  ["Interrupciones constantes", "Cada reserva, modificación o pregunta interrumpe al personal durante el servicio.", Utensils],
  ["Reservas manuales", "Apuntar, comprobar y reorganizar reservas lleva tiempo y aumenta las posibilidades de error.", CalendarCheck],
  ["Mensajes acumulados", "WhatsApp añade otro canal que alguien tiene que revisar y responder.", MessageCircle],
] as const;

export function ProblemSection() {
  return (
    <section id="problema" className="conversion-section problem-conversion">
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
        <div className="problem-grid">
          {problemItems.map(([title, detail, Icon], index) => (
            <article key={title}>
              <div><span>0{index + 1}</span><Icon size={22} /></div>
              <h3>{title}</h3>
              <p>{detail}</p>
            </article>
          ))}
        </div>
        <p className="conversion-closing">
          Alchify convierte todo ese trabajo repetitivo en un proceso automático.
          <ArrowDown size={19} />
        </p>
      </div>
    </section>
  );
}

const processSteps = [
  ["El cliente llama o escribe", "Contacta por teléfono o WhatsApp como hace normalmente."],
  ["Alchify entiende qué necesita", "Una reserva, un cambio, una cancelación o una consulta habitual."],
  ["Consulta el restaurante", "Comprueba disponibilidad, horarios, zonas, mesas y reglas del negocio."],
  ["Lo deja gestionado", "Actualiza la reserva y la disponibilidad, y envía la confirmación correspondiente."],
] as const;

export function ProcessSection() {
  return (
    <section id="como-funciona" className="conversion-section process-conversion">
      <div className="site-container">
        <span className="alchify-rule-label">Cómo funciona</span>
        <div className="section-heading">
          <h2>De una conversación a una reserva gestionada. Automáticamente.</h2>
          <p>
            Alchify no se limita a contestar. Entiende lo que necesita el cliente
            y actúa dentro del sistema de reservas del restaurante.
          </p>
        </div>
        <div className="process-grid">
          {processSteps.map(([title, detail], index) => (
            <article key={title}>
              <span>0{index + 1}</span>
              <h3>{title}</h3>
              <p>{detail}</p>
              {index < processSteps.length - 1 && <ArrowRight aria-hidden="true" />}
            </article>
          ))}
        </div>
        <p className="conversion-closing">
          Sin llamadas pendientes. Sin copiar datos de un sitio a otro. Sin
          obligar al personal a intervenir en cada reserva.
        </p>
      </div>
    </section>
  );
}

const situations = [
  ["“¿Tenéis mesa para seis hoy a las diez?”", "Consulta la disponibilidad real y, si no hay sitio, puede ofrecer horarios alternativos."],
  ["“Vamos a llegar media hora más tarde.”", "Localiza la reserva, comprueba si el cambio es posible y la actualiza."],
  ["“Quiero cancelar la reserva de mañana.”", "Identifica la reserva correcta y procesa la cancelación según las reglas del restaurante."],
  ["“¿Tenéis opciones sin gluten?”", "Responde con la información configurada sobre carta, alérgenos y servicios."],
  ["“Somos catorce para una cena de empresa.”", "Recopila los datos y sigue el flujo definido para grupos o reservas especiales."],
  ["“Quiero hablar con alguien.”", "Cuando hace falta una persona, puede transferir la llamada al equipo."],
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
          {situations.map(([quote, answer], index) => (
            <article key={quote}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <h3>{quote}</h3>
              <p>{answer}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

const automationItems = [
  ["Disponibilidad en tiempo real", "Comprueba si realmente puedes aceptar la reserva antes de confirmarla.", CalendarCheck],
  ["Zonas y preferencias", "Trabaja con terraza, interior, barra u otras zonas configuradas.", Utensils],
  ["Gestión de mesas", "Tiene en cuenta la capacidad real y puede combinar varias mesas.", Table2],
  ["Asignación automática", "Asigna la mesa adecuada cuando corresponde, sin trabajo manual.", Users],
  ["Cambios sincronizados", "Teléfono, WhatsApp y aplicación actualizan el mismo sistema.", RefreshCw],
] as const;

export function AutomationSection() {
  return (
    <section id="automatizacion" className="conversion-section automation-conversion">
      <div className="site-container">
        <span className="alchify-rule-label">El diferencial</span>
        <div className="section-heading">
          <h2>No solo atendemos la reserva. La dejamos gestionada.</h2>
          <p>
            Contestar es solo el principio. Alchify conoce cómo funciona tu
            restaurante y gestiona la reserva de principio a fin.
          </p>
        </div>
        <div className="automation-layout">
          <div className="automation-core">
            <span className="eyebrow">Un único motor de reservas</span>
            <h3>Llamadas, WhatsApp y App comparten disponibilidad y mesas.</h3>
            <div>
              <PhoneCall /><MessageCircle /><CalendarCheck />
            </div>
          </div>
          <div className="automation-list">
            {automationItems.map(([title, detail, Icon]) => (
              <article key={title}>
                <Icon size={20} />
                <div><h3>{title}</h3><p>{detail}</p></div>
                <Check size={17} />
              </article>
            ))}
          </div>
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
          <span className="alchify-rule-label">Tu teléfono de siempre</span>
          <h2>No tienes que cambiar el número de tu restaurante.</h2>
          <p>
            Tus clientes siguen llamando al mismo número. Las llamadas se desvían
            a Alchify y, cuando hace falta una persona, pueden transferirse al
            equipo del restaurante.
          </p>
          <Link href="/asistente-llamadas#inicio" className="service-link">
            Ver cómo funciona <ArrowUpRight size={19} />
          </Link>
        </div>
        <div className="number-flow" aria-label="Flujo de una llamada">
          <span><PhoneCall /> Número habitual</span>
          <ArrowRight />
          <span><CalendarCheck /> Alchify gestiona</span>
          <ArrowRight />
          <span><PhoneForwarded /> Tu equipo, si hace falta</span>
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
        <div className="onboarding-grid">
          {onboarding.map(([title, detail], index) => (
            <article key={title}><span>0{index + 1}</span><h3>{title}</h3><p>{detail}</p></article>
          ))}
        </div>
        <a href="#contacto" className="button button-dark">
          Quiero verlo en mi restaurante <ArrowUpRight size={18} />
        </a>
      </div>
    </section>
  );
}

const security = [
  ["Infraestructura europea", "Los principales servicios se ejecutan en infraestructura ubicada en Europa.", Database],
  ["Acceso protegido", "Cada restaurante accede de forma autenticada a su información y herramientas.", KeyRound],
  ["Datos separados", "La información de cada negocio permanece asociada a su propio entorno.", LockKeyhole],
  ["Privacidad desde el diseño", "Tenemos en cuenta la protección de datos y el uso responsable de IA.", ShieldCheck],
] as const;

export function SecuritySection() {
  return (
    <section id="seguridad" className="conversion-section security-conversion">
      <div className="site-container">
        <span className="alchify-rule-label">Seguridad y privacidad</span>
        <div className="section-heading">
          <h2>Tus reservas son importantes. Tus datos también.</h2>
          <p>
            Alchify está diseñado para gestionar información de clientes y
            restaurantes con una infraestructura segura y preparada para operar
            en Europa.
          </p>
        </div>
        <div className="security-grid">
          {security.map(([title, detail, Icon]) => (
            <article key={title}><Icon /><h3>{title}</h3><p>{detail}</p></article>
          ))}
        </div>
        <Link href="/aviso-legal" className="inline-arrow-link">
          Consultar privacidad <ArrowUpRight size={17} />
        </Link>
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
          <h2>Pruébalo en tu restaurante. Decide después.</h2>
          <p>
            Prueba Alchify durante tus primeros 30 días. Si decides que no es
            para tu restaurante, puedes cancelar y solicitar la devolución del
            importe.
          </p>
          <h3>Sin permanencia.</h3>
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
