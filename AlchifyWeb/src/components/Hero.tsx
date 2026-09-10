"use client";
import Link from "next/link";
import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  Check,
  LayoutGrid,
  MessageCircle,
  PhoneCall,
} from "lucide-react";
import {
  DEMO_DATE,
  reservations,
  demoTables,
  tableReservation,
} from "@/lib/demo-data";
export default function Hero() {
  const [view, setView] = useState("agenda");
  return (
    <section className="alchify-hero product-hero">
      <div className="site-container">
        <div className="hero-overline">
          <span>Sistema de reservas para restaurantes</span>
          <span>Menos interrupciones. Más sala.</span>
        </div>
        <div className="hero-layout">
          <div className="hero-copy">
            <h1>
              Tu sala,
              <br />
              en buenas
              <br />
              <em>manos.</em>
            </h1>
            <p>
              Alchi atiende las llamadas. Tu equipo tiene las reservas, las
              mesas y cada detalle bajo control.
            </p>
            <div className="hero-buttons">
              <Link href="/#demostracion" className="button button-dark">
                Explorar la demo <ArrowUpRight size={19} />
              </Link>
              <Link href="/#contacto" className="hero-text-link">
                Hablemos de tu restaurante <ArrowRight size={16} />
              </Link>
            </div>
            <div className="hero-note">
              <span>Voz</span>
              <i>+</i>
              <span>Alchify App</span>
              <i>+</i>
              <span>WhatsApp</span>
            </div>
          </div>
          <div className="hero-product">
            <div className="hero-preview-top">
              <span className="brand">
                Alchi<span className="brand-accent">fy</span>
              </span>
              <span>Alchi Burger · Demo</span>
            </div>
            <div className="hero-preview-body">
              <div className="hero-preview-heading">
                <div>
                  <span className="eyebrow">Sábado, 12 de septiembre</span>
                  <h2>Todo listo para la cena.</h2>
                </div>
                <span className="hero-preview-mark">
                  <Check size={20} />
                </span>
              </div>
              <div className="hero-preview-tabs">
                <button
                  aria-pressed={view === "agenda"}
                  onClick={() => setView("agenda")}
                >
                  <CalendarDays size={15} /> Agenda
                </button>
                <button
                  aria-pressed={view === "mesas"}
                  onClick={() => setView("mesas")}
                >
                  <LayoutGrid size={15} /> Mesas
                </button>
              </div>
              {view === "agenda" ? (
                <div className="hero-preview-rows">
                  {reservations
                    .filter(
                      (r) => r.date === DEMO_DATE && r.status === "confirmada",
                    )
                    .slice(0, 3)
                    .map((r) => (
                      <Link href="/aplicacion#explorar" key={r.id}>
                        <time>{r.time}</time>
                        <div>
                          <strong>{r.name}</strong>
                          <span>
                            {r.people} personas · {r.zone}
                          </span>
                        </div>
                        <span>{r.tables.map((t) => `M${t}`).join(" + ")}</span>
                        <ArrowUpRight size={15} />
                      </Link>
                    ))}
                </div>
              ) : (
                <div className="hero-mini-tables">
                  {demoTables.slice(0, 8).map((t) => (
                    <Link
                      href="/aplicacion#explorar"
                      key={t.id}
                      className={
                        tableReservation(t.id, DEMO_DATE, "21:30")
                          ? "occupied"
                          : ""
                      }
                    >
                      M{t.id}
                      <small>
                        {tableReservation(t.id, DEMO_DATE, "21:30")
                          ? "Ocupada"
                          : "Libre"}
                      </small>
                    </Link>
                  ))}
                </div>
              )}
              <Link className="hero-preview-footer" href="/aplicacion#explorar">
                Abre una reserva en la demo completa <ArrowRight size={16} />
              </Link>
            </div>
            <div className="hero-channel-strip">
              <span>
                <PhoneCall size={15} /> Por llamada
              </span>
              <span>
                <MessageCircle size={15} /> Por WhatsApp
              </span>
              <span>
                <CalendarDays size={15} /> Desde sala
              </span>
            </div>
            <p className="hero-product-caption">
              Distintos canales. El mismo libro de reservas.
            </p>
          </div>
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
