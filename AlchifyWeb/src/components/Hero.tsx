import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  MessageCircle,
  PanelsTopLeft,
  PhoneCall,
} from "lucide-react";

const channels = [
  {
    icon: PhoneCall,
    number: "01",
    title: "Llamadas",
    detail: "Alchi atiende, consulta disponibilidad y gestiona la reserva.",
  },
  {
    icon: PanelsTopLeft,
    number: "02",
    title: "Alchify App",
    detail: "Agenda, mesas y reservas centralizadas en un mismo sistema.",
  },
  {
    icon: MessageCircle,
    number: "03",
    title: "WhatsApp IA",
    detail: "El cliente también puede consultar y reservar por chat.",
  },
];

export default function Hero() {
  return (
    <section className="alchify-hero product-hero">
      <div className="site-container">
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Menos interrupciones. Más sala.</span>
        </div>

        <div className="hero-layout">
          <div className="hero-copy">
            <h1 style={{ fontSize: "clamp(54px, 5.2vw, 82px)", lineHeight: 0.9 }}>
              Tu restaurante
              <br />
              <em>nunca vuelve a perder</em>
              <br />
              una reserva
              <br />
              al teléfono.
            </h1>
            <p>
              Alchify atiende llamadas, gestiona disponibilidad y centraliza el
              trabajo de sala. Añade la aplicación completa y el chatbot de
              WhatsApp según las necesidades de tu restaurante.
            </p>
            <div className="hero-buttons">
              <Link href="/#demostracion" className="button button-dark">
                Explorar la demo <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablemos de tu restaurante <ArrowRight size={16} />
              </Link>
            </div>
          </div>

          <aside
            className="flex self-stretch flex-col border border-[#11100f] bg-[#11100f] text-[#fffaf3]"
            aria-label="Canales de Alchify"
          >
            <div className="flex items-center justify-between border-b border-white/25 px-6 py-5">
              <span className="text-[10px] font-extrabold uppercase tracking-[0.14em] text-white/60">
                Un sistema · tres canales
              </span>
              <span className="text-[10px] font-semibold text-[#ff5a1f]">
                Todo conectado
              </span>
            </div>

            <div className="flex flex-1 flex-col">
              {channels.map(({ icon: Icon, number, title, detail }) => (
                <div
                  className="group grid flex-1 grid-cols-[42px_42px_1fr_18px] items-center gap-3 border-b border-white/20 px-6 py-5 transition-colors last:border-b-0 hover:bg-white/[0.06]"
                  key={title}
                >
                  <span className="font-['Outfit'] text-2xl font-extrabold text-[#ff5a1f]">
                    {number}
                  </span>
                  <span className="grid h-10 w-10 place-items-center border border-white/30 text-[#ff5a1f]">
                    <Icon size={18} />
                  </span>
                  <div>
                    <strong className="font-['Outfit'] text-lg font-bold">
                      {title}
                    </strong>
                    <p className="mt-1 max-w-[280px] text-xs leading-relaxed text-white/55">
                      {detail}
                    </p>
                  </div>
                  <ArrowUpRight
                    className="text-white/35 transition-colors group-hover:text-[#ff5a1f]"
                    size={16}
                  />
                </div>
              ))}
            </div>

            <div className="border-t border-white/25 px-6 py-5">
              <p className="text-xs leading-relaxed text-white/55">
                Los tres canales trabajan sobre el mismo motor de reservas.
              </p>
            </div>
          </aside>
        </div>

        <div className="hero-bottom">
          <span>Diseñado alrededor del servicio.</span>
          <Link href="/aplicacion">
            Conoce Alchify App <ArrowUpRight size={16} />
          </Link>
        </div>
      </div>
    </section>
  );
}
