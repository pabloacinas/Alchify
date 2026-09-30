"use client";

import { useState } from "react";
import { ArrowLeft, CheckCheck, Mic, MoreVertical, Paperclip, Phone, Smile, UtensilsCrossed, Video } from "lucide-react";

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
            <div className="mt-6 hidden border-t border-white/25 pt-5 text-xs leading-relaxed text-white/55 lg:block">El canal de WhatsApp, incluidas las confirmaciones y avisos, se contrata por separado como complemento.</div>
          </div>

          <div className="grid bg-[#ece5db] p-3 sm:p-7 lg:grid-cols-[minmax(0,500px)_1fr] lg:gap-7">
            <div className="mx-auto w-full max-w-[430px] overflow-hidden border-2 border-[#11100f] bg-[#efeae2]" style={{ borderRadius: 18 }}>
              <div className="flex items-center justify-between bg-[#075e54] px-4 py-1 text-[10px] font-semibold text-white">
                <span>17:43</span><span>5G&nbsp;&nbsp;▮▮▮</span>
              </div>
              <header className="flex items-center gap-2 bg-[#075e54] px-2 pb-3 pt-2 text-white">
                <ArrowLeft className="h-5 w-5 shrink-0" />
                <div className="grid h-10 w-10 shrink-0 place-items-center bg-[#ff5a1f] font-['Outfit'] text-lg font-extrabold text-[#11100f]" style={{ borderRadius: "50%" }}>A</div>
                <div className="min-w-0 flex-1"><div className="truncate font-semibold">Alchi Burger</div><div className="text-[11px] text-white/75">en línea</div></div>
                <Video className="h-5 w-5" /><Phone className="h-5 w-5" /><MoreVertical className="h-5 w-5" />
              </header>
              <div className="min-h-[430px] space-y-2.5 p-3 sm:p-4">
                {scenario.messages.map((message, index) => (
                  <div key={`${active}-${index}`} className={`flex ${message.from === "guest" ? "justify-end" : "justify-start"}`}>
                    <div className={`max-w-[88%] px-3 py-2 text-[13px] leading-relaxed shadow-sm sm:max-w-[82%] ${message.from === "guest" ? "bg-[#d9fdd3]" : "bg-white"}`} style={{ borderRadius: 8 }}>
                      <p>{message.text}</p>
                      <div className="mt-1 flex items-center justify-end gap-1 text-[9px] text-stone-500">{message.time}{message.from === "guest" ? <CheckCheck className="h-3 w-3 text-[#53bdeb]" /> : null}</div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="flex items-center gap-2 bg-[#efeae2] p-2">
                <div className="flex h-11 flex-1 items-center gap-3 bg-white px-3 text-stone-500" style={{ borderRadius: 22 }}><Smile className="h-5 w-5" /><span className="flex-1 text-sm">Mensaje</span><Paperclip className="h-5 w-5" /></div>
                <div className="grid h-11 w-11 place-items-center bg-[#00a884] text-white" style={{ borderRadius: "50%" }}><Mic className="h-5 w-5" /></div>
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
