import { ArrowRight, Check, MessageCircleMore, PhoneCall, Send, Waypoints } from "lucide-react";

const plans = [
  {
    name: "Basic",
    label: "Control manual",
    description: "Para dejar de atender el teléfono y seguir gestionando personalmente las reservas y las mesas.",
    features: ["Asistente de llamadas con IA", "Bandeja de solicitudes en Alchify App", "Aceptar o cancelar solicitudes", "Minutos de llamada incluidos", "SMS y WhatsApp automáticos incluidos"],
  },
  {
    name: "Complete",
    label: "Automatización completa",
    description: "Para automatizar el proceso desde la llamada del cliente hasta la gestión interna y la asignación de mesas.",
    features: ["Asistente de llamadas con IA", "Alchify App completa", "Gestión automática de reservas", "Automatización y asignación de mesas", "Minutos, SMS y WhatsApp incluidos"],
    featured: true,
  },
  {
    name: "Integrated",
    label: "Software existente",
    description: "Para automatizar las reservas manteniendo el software de gestión que el restaurante ya utiliza.",
    features: ["Asistente de llamadas con IA", "Integración con el software existente", "Flujo adaptado a la integración", "Minutos de llamada incluidos", "SMS y WhatsApp automáticos incluidos"],
  },
];

const addons = [
  { icon: PhoneCall, title: "Más minutos", detail: "Amplía el volumen de llamadas incluido." },
  { icon: Send, title: "Más mensajes", detail: "Amplía los SMS o WhatsApp automáticos." },
  { icon: MessageCircleMore, title: "Chatbot WhatsApp", detail: "Añade conversación, consultas y gestión de reservas." },
];

export default function PlansSection() {
  return (
    <section id="planes" className="border-b-2 border-[#11100f] bg-[#11100f] py-24 text-white sm:py-32">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-12 grid gap-7 lg:grid-cols-2 lg:items-end">
          <div>
            <span className="alchify-rule-label mb-6 text-[#ff5a1f]">Planes</span>
            <h2 className="font-['Outfit'] text-4xl font-extrabold leading-[0.95] tracking-[-0.05em] sm:text-6xl">La configuración que encaja <span>con tu sala.</span></h2>
          </div>
          <p className="max-w-lg text-base leading-relaxed text-white/60 lg:justify-self-end">Preparamos cada propuesta según el volumen, los canales y el sistema de reservas del restaurante.</p>
        </div>

        <div className="grid border-2 border-white lg:grid-cols-3">
          {plans.map((plan, index) => (
            <article id={`plan-${plan.name.toLowerCase()}`} key={plan.name} className={`scroll-mt-24 flex flex-col p-6 sm:p-8 lg:border-r-2 lg:border-white lg:last:border-r-0 ${plan.featured ? "bg-[#ff5a1f] text-[#11100f]" : "bg-[#11100f] text-white"} ${index < plans.length - 1 ? "max-lg:border-b-2 max-lg:border-white" : ""}`}>
              <div className={`flex items-center justify-between border-b pb-5 ${plan.featured ? "border-[#11100f]" : "border-white/25"}`}>
                <span className="font-mono text-xs">0{index + 1}</span>
                <span className="text-[10px] font-extrabold uppercase tracking-[0.14em]">{plan.label}</span>
              </div>
              <h3 className="mt-7 font-['Outfit'] text-4xl font-extrabold tracking-[-0.045em]">{plan.name}</h3>
              <p className={`mt-3 min-h-20 text-sm leading-relaxed ${plan.featured ? "text-[#11100f]/75" : "text-white/60"}`}>{plan.description}</p>
              <ul className="mt-7 flex-1 space-y-0">
                {plan.features.map((feature) => <li key={feature} className={`flex gap-3 border-t py-3 text-sm font-semibold ${plan.featured ? "border-[#11100f]/30" : "border-white/20"}`}><Check className={`mt-0.5 h-4 w-4 shrink-0 ${plan.featured ? "" : "text-[#ff5a1f]"}`} />{feature}</li>)}
              </ul>
              <a href="#contacto" className={`group mt-7 inline-flex items-center justify-between border-2 px-5 py-3 font-extrabold transition-colors ${plan.featured ? "border-[#11100f] bg-[#11100f] text-white hover:bg-white hover:text-[#11100f]" : "border-white bg-white text-[#11100f] hover:bg-[#ff5a1f]"}`}>Solicitar propuesta <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" /></a>
            </article>
          ))}
        </div>

        <div className="border-x-2 border-b-2 border-white bg-white text-[#11100f]">
          <div className="grid gap-4 border-b-2 border-[#11100f] bg-[#fffaf3] p-5 sm:grid-cols-[1fr_auto] sm:items-center sm:p-7">
            <div><div className="text-[10px] font-extrabold uppercase tracking-[0.14em] text-[#d83c08]">Complementos para todos los planes</div><h3 className="mt-1 font-['Outfit'] text-2xl font-extrabold">Amplía solo lo que necesites.</h3></div>
            <Waypoints className="hidden h-8 w-8 sm:block" />
          </div>
          <div className="grid sm:grid-cols-3">
            {addons.map(({ icon: Icon, title, detail }) => <div key={title} className="grid grid-cols-[42px_1fr] gap-3 border-b border-[#11100f]/20 p-5 sm:border-b-0 sm:border-r-2 sm:border-[#11100f] sm:last:border-r-0 sm:p-6"><Icon className="h-5 w-5 text-[#ff5a1f]" /><div><div className="font-['Outfit'] font-extrabold">{title}</div><p className="mt-1 text-xs leading-relaxed text-stone-600">{detail}</p></div></div>)}
          </div>
        </div>

        <p className="mt-5 max-w-4xl text-xs leading-relaxed text-white/50"><strong className="text-white">Importante:</strong> todos los planes incluyen una cantidad limitada de minutos, SMS y mensajes automáticos de WhatsApp. El chatbot IA de WhatsApp se contrata por separado.</p>
      </div>
    </section>
  );
}

