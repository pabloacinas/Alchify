import { CalendarCheck, MessageCircle, PhoneCall, PanelsTopLeft, ArrowDown } from "lucide-react";

const entries = [
  { icon: PhoneCall, label: "El cliente llama", detail: "Alchi atiende y entiende la petición." },
  { icon: MessageCircle, label: "El cliente escribe", detail: "El chatbot conversa y gestiona la reserva." },
  { icon: PanelsTopLeft, label: "El equipo actúa", detail: "La sala consulta, crea o modifica desde la app." },
];

export default function ProductOverview() {
  return (
    <section id="producto" className="overflow-hidden border-b-2 border-[#11100f] bg-[#fffaf3] py-24 text-[#11100f] sm:py-32">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid gap-10 border-b-2 border-[#11100f] pb-12 lg:grid-cols-[0.9fr_1.1fr] lg:items-end">
          <div>
            <span className="alchify-rule-label mb-6">Cómo funciona</span>
            <h2 className="max-w-3xl font-['Outfit'] text-4xl font-extrabold leading-[0.95] tracking-[-0.05em] sm:text-6xl">Una reserva entra. <span className="text-[#ff5a1f]">Todo se sincroniza.</span></h2>
          </div>
          <p className="max-w-xl text-base font-medium leading-relaxed text-stone-600 sm:text-lg lg:justify-self-end">Voz, aplicación y WhatsApp trabajan sobre la misma disponibilidad, las mismas reglas del restaurante y un único registro de reservas.</p>
        </div>

        <div id="como-funciona" className="grid border-x-2 border-b-2 border-[#11100f] lg:grid-cols-[1fr_0.72fr_1fr]">
          <div className="divide-y-2 divide-[#11100f] bg-white">
            {entries.map(({ icon: Icon, label, detail }, index) => (
              <div key={label} className="grid grid-cols-[46px_1fr] gap-4 p-5 sm:p-7">
                <div className="grid h-11 w-11 place-items-center border-2 border-[#11100f] bg-[#fffaf3]"><Icon className="h-5 w-5" /></div>
                <div>
                  <div className="text-[10px] font-extrabold uppercase tracking-[0.14em] text-[#d83c08]">Entrada 0{index + 1}</div>
                  <h3 className="mt-1 font-['Outfit'] text-xl font-extrabold">{label}</h3>
                  <p className="mt-1 text-sm leading-relaxed text-stone-600">{detail}</p>
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-col items-center justify-center border-y-2 border-[#11100f] bg-[#ff5a1f] p-8 text-center lg:border-x-2 lg:border-y-0">
            <CalendarCheck className="h-11 w-11" />
            <div className="mt-4 text-[10px] font-extrabold uppercase tracking-[0.16em]">Núcleo compartido</div>
            <h3 className="mt-2 font-['Outfit'] text-3xl font-extrabold leading-none">Motor de reservas</h3>
            <ArrowDown className="my-5 h-6 w-6 lg:-rotate-90" />
            <p className="text-sm font-semibold leading-relaxed">Disponibilidad · horarios · zonas · mesas · contexto</p>
          </div>

          <div className="grid content-center bg-[#11100f] p-6 text-white sm:p-8">
            {["Comprueba disponibilidad", "Aplica las reglas de sala", "Registra y actualiza", "Informa al equipo"].map((item, index) => (
              <div key={item} className="grid grid-cols-[34px_1fr] items-center border-t border-white/25 py-4 last:border-b">
                <span className="font-mono text-xs text-[#ff5a1f]">0{index + 1}</span>
                <span className="font-['Outfit'] text-lg font-bold">{item}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
