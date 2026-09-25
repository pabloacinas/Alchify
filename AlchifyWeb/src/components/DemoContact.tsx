import { ArrowUpRight, MessageCircle, PhoneCall } from "lucide-react";

const rawPhone = process.env.NEXT_PUBLIC_LIVE_CALL_PHONE?.trim() || "984170593";
const digits = rawPhone.replace(/\D/g, "");
const phone = digits.length === 9 ? `34${digits}` : digits;
const validPhone = /^34\d{9}$/.test(phone);
const national = phone.slice(2);
const displayPhone = `+34 ${national.slice(0, 3)} ${national.slice(3, 6)} ${national.slice(6)}`;

export default function DemoContact() {
  if (!validPhone) return null;

  return (
    <aside
      className="demo-contact-card mb-8 grid overflow-hidden border border-[#11100f] bg-[#11100f] text-[#fffaf3] md:grid-cols-[minmax(0,1fr)_auto]"
      aria-label="Contacta con la demo de Alchify"
    >
      <div className="demo-contact-copy px-6 py-6 sm:px-8 sm:py-7">
        <div className="mb-4 text-[10px] font-extrabold uppercase tracking-[0.13em] text-[#ff5a1f]">
          Demo en directo
        </div>
        <h3 className="font-['Outfit'] text-2xl font-extrabold tracking-[-0.035em] sm:text-3xl">
          Pruébalo como lo haría un cliente real.
        </h3>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-white/65">
          Llama al número de demostración o abre una conversación por WhatsApp.
        </p>
        <a
          href={`tel:+${phone}`}
          className="mt-4 inline-block font-['Outfit'] text-xl font-extrabold tracking-[-0.02em] text-[#ff5a1f] sm:text-2xl"
          aria-label={`Llamar al número de demostración ${displayPhone}`}
        >
          {displayPhone}
        </a>
      </div>
      <div className="demo-contact-actions grid border-t border-white/20 sm:grid-cols-2 md:min-w-[220px] md:grid-cols-1 md:border-l md:border-t-0">
        <a
          href={`tel:+${phone}`}
          className="flex min-h-[66px] items-center justify-between gap-4 border-b border-white/20 px-6 text-sm font-bold transition-colors hover:bg-[#ff5a1f] hover:text-[#11100f] sm:border-b-0 sm:border-r md:border-b md:border-r-0"
        >
          <span className="flex items-center gap-3"><PhoneCall size={18} /> Llamar ahora</span>
          <ArrowUpRight size={17} />
        </a>
        <a
          href={`https://wa.me/${phone}`}
          target="_blank"
          rel="noreferrer"
          className="flex min-h-[66px] items-center justify-between gap-4 px-6 text-sm font-bold transition-colors hover:bg-[#ff5a1f] hover:text-[#11100f]"
        >
          <span className="flex items-center gap-3"><MessageCircle size={18} /> Abrir WhatsApp</span>
          <ArrowUpRight size={17} />
        </a>
      </div>
    </aside>
  );
}
