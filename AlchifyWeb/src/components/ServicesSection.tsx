import { ArrowRight, CalendarDays, MessageCircle, PhoneCall, Utensils } from "lucide-react";

const voiceFeatures = ["Atiende llamadas con voz natural", "Crea, modifica y cancela reservas", "Responde sobre carta, horarios y alérgenos", "Envía confirmaciones automáticas"];

export default function ServicesSection() {
  return (
    <section id="servicios" className="border-b-2 border-[#11100f] bg-white py-24 text-[#11100f] sm:py-32">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-12 grid gap-7 lg:grid-cols-2 lg:items-end">
          <div>
            <span className="alchify-rule-label mb-6">Servicios</span>
            <h2 className="font-['Outfit'] text-4xl font-extrabold leading-[0.95] tracking-[-0.05em] sm:text-6xl">Empieza por la voz. <span>Amplía el sistema.</span></h2>
          </div>
          <p className="max-w-lg text-base font-medium leading-relaxed text-stone-600 lg:justify-self-end">El asistente telefónico es la base. La aplicación completa, las integraciones y el chatbot de WhatsApp adaptan Alchify a la operativa de cada restaurante.</p>
        </div>

        <div className="grid border-2 border-[#11100f] lg:grid-cols-2">
          <article className="bg-[#ff5a1f] p-6 sm:p-9 lg:border-r-2 lg:border-[#11100f]">
            <div className="flex items-start justify-between gap-4 border-b-2 border-[#11100f] pb-6">
              <div className="grid h-14 w-14 place-items-center border-2 border-[#11100f] bg-[#11100f] text-white"><PhoneCall className="h-7 w-7" /></div>
              <span className="border-2 border-[#11100f] px-3 py-2 text-[10px] font-extrabold uppercase tracking-[0.14em]">Servicio base</span>
            </div>
            <h3 className="mt-8 max-w-lg font-['Outfit'] text-4xl font-extrabold leading-[0.94] tracking-[-0.045em] sm:text-5xl">Asistente de llamadas con IA</h3>
            <p className="mt-5 max-w-xl text-base font-semibold leading-relaxed">Alchi atiende el teléfono mientras el equipo se concentra en el servicio. Conversa con naturalidad y ejecuta la gestión en el sistema.</p>
            <div className="mt-8 grid border-y-2 border-[#11100f] sm:grid-cols-2">
              {voiceFeatures.map((feature, index) => <div key={feature} className="flex gap-3 border-b border-[#11100f]/30 py-3 text-sm font-bold sm:odd:border-r sm:odd:pr-4 sm:even:pl-4"><span className="font-mono text-xs">0{index + 1}</span>{feature}</div>)}
            </div>
            <a href="#demo-llamada" className="group mt-7 inline-flex items-center gap-2 font-extrabold underline decoration-2 underline-offset-4">Escuchar una llamada <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" /></a>
          </article>

          <div className="grid divide-y-2 divide-[#11100f]">
            <article className="grid gap-6 bg-[#fffaf3] p-6 sm:grid-cols-[64px_1fr] sm:p-9">
              <div className="grid h-14 w-14 place-items-center border-2 border-[#11100f] bg-white"><CalendarDays className="h-7 w-7" /></div>
              <div>
                <div className="text-[10px] font-extrabold uppercase tracking-[0.14em] text-[#d83c08]">Según el plan</div>
                <h3 className="mt-2 font-['Outfit'] text-3xl font-extrabold tracking-[-0.035em]">Alchify App</h3>
                <p className="mt-3 text-sm leading-relaxed text-stone-600">Desde una bandeja sencilla de solicitudes hasta la gestión completa de agenda, reservas, estados y asignación automática o manual de mesas.</p>
                <div className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-xs font-bold"><span>Agenda</span><span>Mesas</span><span>Estados</span><span>Avisos</span></div>
              </div>
            </article>

            <article className="grid gap-6 bg-[#11100f] p-6 text-white sm:grid-cols-[64px_1fr] sm:p-9">
              <div className="grid h-14 w-14 place-items-center border-2 border-white bg-[#ff5a1f] text-[#11100f]"><MessageCircle className="h-7 w-7" /></div>
              <div>
                <div className="text-[10px] font-extrabold uppercase tracking-[0.14em] text-[#ff5a1f]">Complemento independiente</div>
                <h3 className="mt-2 font-['Outfit'] text-3xl font-extrabold tracking-[-0.035em]">Chatbot IA de WhatsApp</h3>
                <p className="mt-3 text-sm leading-relaxed text-white/65">Los clientes pueden consultar información y crear, modificar o cancelar reservas conversando por WhatsApp.</p>
                <div className="mt-5 flex items-center gap-2 text-xs font-bold text-white/80"><Utensils className="h-4 w-4 text-[#ff5a1f]" />Carta, horarios, alérgenos y contexto propio</div>
              </div>
            </article>
          </div>
        </div>
      </div>
    </section>
  );
}
