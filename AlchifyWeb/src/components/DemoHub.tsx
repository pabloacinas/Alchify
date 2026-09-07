"use client";

import { useState } from "react";
import { CalendarDays, Grid2X2, MessageCircle, PhoneCall, PhoneOutgoing } from "lucide-react";
import InteractiveDemo from "@/components/InteractiveDemo";
import ReservationEngine from "@/components/ReservationEngine";
import TableAvailability from "@/components/TableAvailability";
import VoiceAudition from "@/components/VoiceAudition";
import WhatsAppDemo from "@/components/WhatsAppDemo";

type DemoId = "llamada" | "agenda" | "mesas" | "whatsapp";

const tabs: { id: DemoId; label: string; detail: string; icon: typeof PhoneCall }[] = [
  { id: "llamada", label: "Llamada", detail: "Voz y reserva en directo", icon: PhoneCall },
  { id: "agenda", label: "Agenda", detail: "Libro de reservas", icon: CalendarDays },
  { id: "mesas", label: "Mesas", detail: "Ocupación y asignación", icon: Grid2X2 },
  { id: "whatsapp", label: "WhatsApp", detail: "Chatbot conversacional", icon: MessageCircle },
];

const configuredPhone = process.env.NEXT_PUBLIC_DEMO_PHONE || "984170593";
const demoPhoneDigits = configuredPhone.replace(/\D/g, "");
const internationalPhone = demoPhoneDigits.length === 9 ? `34${demoPhoneDigits}` : demoPhoneDigits;
const displayPhone = demoPhoneDigits.length === 9
  ? demoPhoneDigits.replace(/(\d{3})(\d{3})(\d{3})/, "$1 $2 $3")
  : configuredPhone;

export default function DemoHub() {
  const [active, setActive] = useState<DemoId>("llamada");

  return (
    <div id="demostracion" className="scroll-mt-20 border-b-2 border-[#11100f] bg-[#ff5a1f] text-[#11100f]">
      <section className="py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:items-end">
            <div>
              <span className="alchify-rule-label mb-5">Demostración</span>
              <h2 className="font-['Outfit'] text-4xl font-extrabold leading-[0.92] tracking-[-0.055em] sm:text-6xl">No te lo contamos. <em className="not-italic text-white">Pruébalo.</em></h2>
            </div>
            <p className="max-w-lg text-base font-semibold leading-relaxed lg:justify-self-end">Cambia de vista para ver cómo se atiende al cliente y cómo trabaja el equipo dentro del mismo sistema.</p>
          </div>

          <div role="tablist" aria-label="Demostraciones de Alchify" className="mt-10 grid grid-cols-2 border-2 border-[#11100f] bg-white lg:grid-cols-4">
            {tabs.map(({ id, label, detail, icon: Icon }) => (
              <button key={id} id={`tab-${id}`} role="tab" type="button" aria-selected={active === id} aria-controls={`panel-${id}`} onClick={() => setActive(id)} className={`min-h-24 border-[#11100f] p-4 text-left transition-colors odd:border-r-2 max-lg:border-b-2 lg:border-r-2 lg:last:border-r-0 ${active === id ? "bg-[#11100f] text-white" : "bg-white hover:bg-[#fffaf3]"}`}>
                <div className="flex items-center gap-2 font-['Outfit'] text-lg font-extrabold"><Icon className={`h-5 w-5 ${active === id ? "text-[#ff5a1f]" : ""}`} />{label}</div>
                <p className={`mt-1 text-xs ${active === id ? "text-white/55" : "text-stone-500"}`}>{detail}</p>
              </button>
            ))}
          </div>

          <div className="grid border-x-2 border-b-2 border-[#11100f] bg-[#11100f] text-white lg:grid-cols-[1fr_auto_auto] lg:items-center">
            <div className="border-b border-white/20 p-5 lg:border-b-0">
              <div className="text-[10px] font-extrabold uppercase tracking-[0.14em] text-[#ff5a1f]">Prueba real · Alchi Burger</div>
              <p className="mt-1 text-sm leading-relaxed text-white/65">Haz una reserva de prueba por llamada o WhatsApp, sin compromiso.</p>
            </div>
            <a href={`tel:+${internationalPhone}`} className="flex items-center justify-between gap-4 border-b border-white/20 px-5 py-4 font-extrabold transition-colors hover:bg-white hover:text-[#11100f] lg:border-b-0 lg:border-l lg:border-white/25">
              <PhoneOutgoing className="h-5 w-5 text-[#ff5a1f]" />
              <span>Llamar al {displayPhone}</span>
            </a>
            <a href={`https://wa.me/${internationalPhone}`} target="_blank" rel="noreferrer" className="flex items-center justify-between gap-4 px-5 py-4 font-extrabold transition-colors hover:bg-[#ff5a1f] hover:text-[#11100f] lg:border-l lg:border-white/25">
              <MessageCircle className="h-5 w-5 text-[#ff5a1f]" />
              <span>Probar por WhatsApp</span>
            </a>
          </div>
        </div>
      </section>

      <div id="panel-llamada" role="tabpanel" aria-labelledby="tab-llamada" hidden={active !== "llamada"}><VoiceAudition /><InteractiveDemo /></div>
      <div id="panel-agenda" role="tabpanel" aria-labelledby="tab-agenda" hidden={active !== "agenda"}><ReservationEngine /></div>
      <div id="panel-mesas" role="tabpanel" aria-labelledby="tab-mesas" hidden={active !== "mesas"}><TableAvailability /></div>
      <div id="panel-whatsapp" role="tabpanel" aria-labelledby="tab-whatsapp" hidden={active !== "whatsapp"}><WhatsAppDemo /></div>
    </div>
  );
}
