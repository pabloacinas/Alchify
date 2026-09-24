import { ArrowUpRight, MessageCircle, PhoneCall } from "lucide-react";

const raw = process.env.NEXT_PUBLIC_DEMO_PHONE || "984170593";
const digits = raw.replace(/\D/g, "");
const phone = digits.length === 9 ? `34${digits}` : digits;
const national = phone.startsWith("34") ? phone.slice(2) : phone;
const displayPhone = national.length === 9
  ? `+34 ${national.slice(0, 3)} ${national.slice(3, 6)} ${national.slice(6)}`
  : `+${phone}`;

export default function DemoContact() {
  return (
    <aside
      className="demo-contact-card mb-8 grid overflow-hidden border border-[#11100f] bg-[#11100f] text-[#fffaf3] md:grid-cols-[minmax(0,1fr)_auto]"
      aria-label="Prueba Alchify en tiempo real"
    >
      <div className="demo-contact-copy px-6 py-6 sm:px-8 sm:py-7">
        <div className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-2 text-[10px] font-extrabold uppercase tracking-[0.13em]">
          <span className="text-[#ff5a1f]">Demo en directo</span>
          <span className="text-white/35">·</span>
          <span className="text-white/60">Restaurante de prueba · Ronda 14 Avilés</span>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between sm:gap-8">
          <div>
            <h3 className="font-['Outfit'] text-2xl font-extrabold tracking-[-0.035em] sm:text-3xl">
              Pruébalo como lo haría un cliente real.
            </h3>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-white/65">
              Llama o escribe por WhatsApp y comprueba cómo Alchify atiende y
              gestiona una reserva. No es una grabación ni una simulación: estás
              hablando con el mismo sistema que puede utilizar un restaurante.
            </p>
          </div>
          <a
            href={`tel:+${phone}`}
            className="shrink-0 font-['Outfit'] text-xl font-extrabold tracking-[-0.02em] text-[#ff5a1f] sm:text-2xl"
            aria-label={`Llamar al número de demostración ${displayPhone}`}
          >
            {displayPhone}
          </a>
        </div>
      </div>

      <div className="demo-contact-actions grid border-t border-white/20 sm:grid-cols-2 md:min-w-[360px] md:grid-cols-1 md:border-l md:border-t-0">
        <a
          href={`tel:+${phone}`}
          className="flex min-h-[66px] items-center justify-between gap-4 border-b border-white/20 px-6 text-sm font-bold transition-colors hover:bg-[#ff5a1f] hover:text-[#11100f] sm:border-b-0 sm:border-r md:border-b md:border-r-0"
        >
          <span className="flex items-center gap-3">
            <PhoneCall size={18} /> Llamar ahora
          </span>
          <ArrowUpRight size={17} />
        </a>
        <a
          href={`https://wa.me/${phone}`}
          target="_blank"
          rel="noreferrer"
          className="flex min-h-[66px] items-center justify-between gap-4 px-6 text-sm font-bold transition-colors hover:bg-[#ff5a1f] hover:text-[#11100f]"
        >
          <span className="flex items-center gap-3">
            <MessageCircle size={18} /> Abrir WhatsApp
          </span>
          <ArrowUpRight size={17} />
        </a>
      </div>
    </aside>
  );
}
