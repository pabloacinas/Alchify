"use client";

import { useState } from "react";
import { Check, CheckCheck, MessageCircle, UtensilsCrossed } from "lucide-react";

type Scenario = "crear" | "cambiar" | "consultar";

const scenarios: Record<Scenario, { label: string; result: string; messages: { from: "guest" | "alchi"; text: string; time: string }[] }> = {
  crear: {
    label: "Crear reserva",
    result: "Reserva registrada · Terraza · 4 personas",
    messages: [
      { from: "guest", text: "Hola, ¿tenéis mesa mañana para 4 a las 21:30?", time: "17:42" },
      { from: "alchi", text: "Sí, tengo disponibilidad. ¿Prefieres comedor interior o terraza?", time: "17:42" },
      { from: "guest", text: "Terraza, a nombre de Marta.", time: "17:43" },
      { from: "alchi", text: "Perfecto. Reserva para 4 mañana a las 21:30 en terraza, a nombre de Marta. ¿La confirmo?", time: "17:43" },
      { from: "guest", text: "Sí", time: "17:43" },
      { from: "alchi", text: "Reserva confirmada. Te esperamos mañana.", time: "17:43" },
    ],
  },
  cambiar: {
    label: "Modificar reserva",
    result: "Reserva actualizada · 22:00 · 6 personas",
    messages: [
      { from: "guest", text: "Quiero cambiar mi reserva de esta noche. Somos 6 y llegaríamos a las 22:00.", time: "18:06" },
      { from: "alchi", text: "He encontrado tu reserva a las 21:30 para 4 personas. Hay disponibilidad a las 22:00 para 6.", time: "18:06" },
      { from: "alchi", text: "Voy a cambiarla a 6 personas a las 22:00. ¿Confirmas?", time: "18:07" },
      { from: "guest", text: "Confirmo", time: "18:07" },
      { from: "alchi", text: "Cambio realizado. Tu reserva queda actualizada.", time: "18:07" },
    ],
  },
  consultar: {
    label: "Consultar información",
    result: "Respuesta basada en el contexto del restaurante",
    messages: [
      { from: "guest", text: "¿Tenéis opciones sin gluten? ¿Y hasta qué hora servís cenas?", time: "12:18" },
      { from: "alchi", text: "Sí. Disponemos de varias opciones sin gluten y podemos adaptar algunos platos. La cocina de cenas admite pedidos hasta las 23:00.", time: "12:18" },
      { from: "alchi", text: "Si me indicas alguna alergia concreta, te explico las opciones disponibles.", time: "12:18" },
    ],
  },
};

export default function WhatsAppDemo() {
  const [active, setActive] = useState<Scenario>("crear");
  const scenario = scenarios[active];

  return (
    <section id="demo-whatsapp" className="border-b-2 border-[#11100f] bg-[#fffaf3] py-20 text-[#11100f] sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-9 grid gap-6 lg:grid-cols-2 lg:items-end">
          <div>
            <span className="alchify-rule-label mb-5">Chatbot IA · WhatsApp</span>
            <h2 className="font-['Outfit'] text-4xl font-extrabold leading-[0.95] tracking-[-0.05em] sm:text-6xl">La reserva también puede empezar <span>por escrito.</span></h2>
          </div>
          <p className="max-w-lg text-base leading-relaxed text-stone-600 lg:justify-self-end">Prueba tres conversaciones habituales. El chatbot interpreta la petición, consulta el sistema y pide confirmación antes de aplicar cambios.</p>
        </div>

        <div className="grid border-2 border-[#11100f] bg-white lg:grid-cols-[300px_1fr]">
          <div className="border-b-2 border-[#11100f] bg-[#11100f] p-4 text-white lg:border-b-0 lg:border-r-2">
            <div className="mb-4 text-[10px] font-extrabold uppercase tracking-[0.14em] text-white/50">Elige un caso</div>
            <div className="grid grid-cols-3 lg:grid-cols-1">
              {(Object.keys(scenarios) as Scenario[]).map((key, index) => (
                <button key={key} type="button" onClick={() => setActive(key)} aria-pressed={active === key} className={`min-h-16 border border-white/25 px-3 py-3 text-left text-xs font-extrabold transition-colors sm:text-sm lg:min-h-20 lg:px-4 ${active === key ? "bg-[#ff5a1f] text-[#11100f]" : "bg-transparent text-white hover:bg-white hover:text-[#11100f]"}`}>
                  <span className="mb-1 block font-mono text-[10px] opacity-60">0{index + 1}</span>{scenarios[key].label}
                </button>
              ))}
            </div>
            <div className="mt-6 hidden border-t border-white/25 pt-5 text-xs leading-relaxed text-white/55 lg:block">Chatbot de WhatsApp ≠ mensajes automáticos de confirmación incluidos en los planes.</div>
          </div>

          <div className="grid bg-[#ece5db] p-3 sm:p-7 lg:grid-cols-[minmax(0,540px)_1fr] lg:gap-7">
            <div className="mx-auto w-full max-w-[540px] border-2 border-[#11100f] bg-[#e7ded1]">
              <header className="flex items-center gap-3 border-b-2 border-[#11100f] bg-[#ff5a1f] px-4 py-3">
                <div className="grid h-10 w-10 place-items-center border-2 border-[#11100f] bg-[#11100f] text-white"><MessageCircle className="h-5 w-5" /></div>
                <div><div className="font-['Outfit'] font-extrabold">Alchi · Restaurante</div><div className="text-[11px] font-semibold">Asistente por WhatsApp</div></div>
              </header>
              <div className="min-h-[410px] space-y-3 p-3 sm:p-5">
                {scenario.messages.map((message, index) => (
                  <div key={`${active}-${index}`} className={`flex ${message.from === "guest" ? "justify-end" : "justify-start"}`}>
                    <div className={`max-w-[88%] border-2 border-[#11100f] px-3 py-2.5 text-sm leading-relaxed sm:max-w-[78%] ${message.from === "guest" ? "bg-white" : "bg-[#fffaf3]"}`}>
                      <p>{message.text}</p>
                      <div className="mt-1 flex items-center justify-end gap-1 text-[9px] text-stone-500">{message.time}{message.from === "guest" ? <CheckCheck className="h-3 w-3 text-[#d83c08]" /> : <Check className="h-3 w-3" />}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <aside className="mt-3 border-2 border-[#11100f] bg-white p-5 lg:mt-0 lg:self-end">
              <UtensilsCrossed className="h-7 w-7 text-[#ff5a1f]" />
              <div className="mt-4 text-[10px] font-extrabold uppercase tracking-[0.14em]">Resultado en el sistema</div>
              <p className="mt-2 font-['Outfit'] text-2xl font-extrabold leading-tight">{scenario.result}</p>
              <div className="mt-5 border-t-2 border-[#11100f] pt-4 text-xs leading-relaxed text-stone-600">La agenda y la disponibilidad quedan alineadas con el resto de canales.</div>
            </aside>
          </div>
        </div>
      </div>
    </section>
  );
}
