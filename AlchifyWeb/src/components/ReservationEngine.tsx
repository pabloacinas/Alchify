"use client";

import Image from "next/image";
import React, { useState } from "react";
import {
  CalendarDays,
  CheckCircle2,
  ChevronRight,
  Clock3,
  MapPin,
  Search,
  SlidersHorizontal,
  Users,
  Utensils,
  XCircle,
} from "lucide-react";

type TimeFilter = "all" | "lunch" | "dinner" | "range";
type ReservationStatus = "confirmada" | "finalizada" | "cancelada";

type Reservation = {
  id: string;
  time: string;
  name: string;
  phone: string;
  guests: number;
  area: string;
  table: string;
  status: ReservationStatus;
};

const reservations: Reservation[] = [
  { id: "080274", time: "21:00", name: "Jose", phone: "684 532 895", guests: 6, area: "Terraza", table: "M21 (6p)", status: "confirmada" },
  { id: "080281", time: "13:30", name: "Elena Fernández", phone: "611 428 730", guests: 2, area: "Comedor Interior", table: "M04 (2p)", status: "confirmada" },
  { id: "080286", time: "14:30", name: "Marcos García", phone: "622 914 508", guests: 4, area: "Comedor Exterior", table: "M12 (4p)", status: "finalizada" },
  { id: "080291", time: "20:30", name: "Lucía Menéndez", phone: "633 205 147", guests: 3, area: "Comedor Interior", table: "M08 (4p)", status: "confirmada" },
  { id: "080297", time: "22:00", name: "Daniel Álvarez", phone: "695 781 320", guests: 8, area: "Terraza", table: "M23 + M24", status: "confirmada" },
  { id: "080302", time: "15:00", name: "Irene Suárez", phone: "677 349 861", guests: 5, area: "Comedor Exterior", table: "M14 (6p)", status: "cancelada" },
];

const timeFilters: Array<{ id: TimeFilter; label: string }> = [
  { id: "all", label: "Todo el día" },
  { id: "lunch", label: "Comida" },
  { id: "dinner", label: "Cena" },
  { id: "range", label: "Rango horario" },
];

const statusStyles: Record<ReservationStatus, string> = {
  confirmada: "border-[#8fc7b5] bg-[#e8f4ef] text-[#256852]",
  finalizada: "border-[#c7c1b8] bg-[#f0ede7] text-[#5f5a53]",
  cancelada: "border-[#e7a69a] bg-[#fff0ec] text-[#9e3927]",
};

const statusLabels: Record<ReservationStatus, string> = {
  confirmada: "Confirmada",
  finalizada: "Finalizada",
  cancelada: "Cancelada",
};

function toMinutes(time: string) {
  const [hours, minutes] = time.split(":").map(Number);
  return hours * 60 + minutes;
}

export default function ReservationEngine() {
  const [timeFilter, setTimeFilter] = useState<TimeFilter>("all");
  const [rangeStart, setRangeStart] = useState("13:00");
  const [rangeEnd, setRangeEnd] = useState("22:30");
  const [query, setQuery] = useState("");

  const normalizedQuery = query.trim().toLocaleLowerCase("es");
  const startMinutes = toMinutes(rangeStart);
  const endMinutes = toMinutes(rangeEnd);

  const filteredReservations = reservations.filter((reservation) => {
    const reservationMinutes = toMinutes(reservation.time);
    const matchesTime =
      timeFilter === "all" ||
      (timeFilter === "lunch" && reservationMinutes < 18 * 60) ||
      (timeFilter === "dinner" && reservationMinutes >= 18 * 60) ||
      (timeFilter === "range" && reservationMinutes >= startMinutes && reservationMinutes <= endMinutes);

    const matchesQuery =
      normalizedQuery.length === 0 ||
      reservation.name.toLocaleLowerCase("es").includes(normalizedQuery) ||
      reservation.phone.replaceAll(" ", "").includes(normalizedQuery.replaceAll(" ", ""));

    return matchesTime && matchesQuery;
  });

  return (
    <section className="overflow-hidden border-b border-stone-200 bg-[#fffaf3] py-24 text-[#11100f] sm:py-32">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto mb-12 max-w-3xl text-center sm:mb-16">
          <h2 className="font-['Outfit'] text-3xl font-extrabold leading-tight tracking-tight text-[#11100f] sm:text-5xl">
            Adiós al libro de <span className="text-[#ff5a1f]">papel.</span>
          </h2>
          <p className="mt-5 text-base leading-relaxed text-stone-600 sm:text-lg">
            El tradicional libro de reservas de tu restaurante se sustituye por un libro digital respaldado por una base de datos real. Todo tu equipo tiene acceso inmediato y sincronizado a través de la app de Alchify, asegurando que cada asignación es precisa y sin solapamientos.
          </p>
        </div>

        <div className="mx-auto max-w-[1120px] overflow-hidden border-2 border-[#11100f] bg-white">
          <header className="flex flex-col gap-5 border-b-2 border-[#11100f] bg-[#11100f] p-4 text-white sm:p-6 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex min-w-0 items-center gap-3">
              <Image src="/LogoCircular.png" width={42} height={42} alt="" className="shrink-0" />
              <div className="min-w-0">
                <div className="flex items-baseline gap-2">
                  <span className="font-['Outfit'] text-xl font-extrabold tracking-tight">
                    Alchi<span className="text-[#ff5a1f]">fy</span>
                  </span>
                  <span className="text-xs font-bold uppercase tracking-[0.12em] text-white/50">Agenda</span>
                </div>
                <p className="truncate text-xs text-white/65">Hoy · Lunes, 7 de septiembre</p>
              </div>
            </div>

            <label className="relative block w-full lg:max-w-xs">
              <span className="sr-only">Buscar por cliente o teléfono</span>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-500" aria-hidden="true" />
              <input
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Buscar cliente o teléfono"
                className="h-11 w-full border-2 border-white bg-white pl-10 pr-3 text-sm font-medium text-[#11100f] outline-none placeholder:text-stone-400 focus:border-[#ff5a1f]"
              />
            </label>
          </header>

          <div className="border-b-2 border-[#11100f] bg-[#f2ece2] p-3 sm:p-4">
            <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
              {timeFilters.map((filter) => (
                <button
                  key={filter.id}
                  type="button"
                  onClick={() => setTimeFilter(filter.id)}
                  aria-pressed={timeFilter === filter.id}
                  className={`flex min-h-12 items-center justify-center gap-2 border-2 border-[#11100f] px-3 py-2 text-sm font-extrabold transition-colors ${
                    timeFilter === filter.id
                      ? "bg-[#ff5a1f] text-[#11100f]"
                      : "bg-white text-[#11100f] hover:bg-[#fffaf3]"
                  }`}
                >
                  {filter.id === "all" ? <Clock3 className="h-4 w-4" aria-hidden="true" /> : null}
                  {filter.id === "lunch" ? <Utensils className="h-4 w-4" aria-hidden="true" /> : null}
                  {filter.id === "dinner" ? <CalendarDays className="h-4 w-4" aria-hidden="true" /> : null}
                  {filter.id === "range" ? <SlidersHorizontal className="h-4 w-4" aria-hidden="true" /> : null}
                  <span>{filter.label}</span>
                </button>
              ))}
            </div>

            {timeFilter === "range" ? (
              <div className="mt-3 grid grid-cols-2 gap-2 border-2 border-[#11100f] bg-white p-3 sm:ml-auto sm:max-w-sm">
                <label className="text-xs font-bold uppercase tracking-[0.08em] text-stone-600">
                  Desde
                  <input
                    type="time"
                    value={rangeStart}
                    onChange={(event) => setRangeStart(event.target.value)}
                    className="mt-1 block h-10 w-full border-2 border-[#11100f] bg-[#fffaf3] px-2 text-sm font-bold text-[#11100f] outline-none focus:border-[#ff5a1f]"
                  />
                </label>
                <label className="text-xs font-bold uppercase tracking-[0.08em] text-stone-600">
                  Hasta
                  <input
                    type="time"
                    value={rangeEnd}
                    onChange={(event) => setRangeEnd(event.target.value)}
                    className="mt-1 block h-10 w-full border-2 border-[#11100f] bg-[#fffaf3] px-2 text-sm font-bold text-[#11100f] outline-none focus:border-[#ff5a1f]"
                  />
                </label>
              </div>
            ) : null}
          </div>

          <div className="hidden grid-cols-[92px_minmax(180px,1.35fr)_minmax(160px,1fr)_minmax(150px,1fr)_150px_32px] border-b border-[#11100f] bg-[#ff5a1f] px-5 py-3 text-[11px] font-extrabold uppercase tracking-[0.1em] text-[#11100f] md:grid">
            <span>Hora</span>
            <span>Cliente</span>
            <span>Reserva</span>
            <span>Mesa</span>
            <span>Estado</span>
            <span aria-hidden="true" />
          </div>

          <div className="divide-y-2 divide-[#11100f]">
            {filteredReservations.map((reservation) => (
              <article
                key={reservation.id}
                className="grid grid-cols-[76px_1fr_24px] gap-x-3 bg-white p-4 transition-colors hover:bg-[#fff7ef] md:grid-cols-[92px_minmax(180px,1.35fr)_minmax(160px,1fr)_minmax(150px,1fr)_150px_32px] md:items-center md:px-5 md:py-4"
              >
                <div className="row-span-3 self-start border-r-2 border-[#ff5a1f] pr-3 md:row-auto md:self-center md:border-r-0 md:pr-0">
                  <div className="font-['Outfit'] text-2xl font-extrabold leading-none tracking-tight text-[#11100f]">{reservation.time}</div>
                  <div className="mt-1 text-[10px] font-bold uppercase tracking-[0.1em] text-[#b34b25]">Reserva</div>
                </div>

                <div className="min-w-0">
                  <h3 className="truncate text-base font-extrabold text-[#11100f]">{reservation.name}</h3>
                  <p className="mt-0.5 text-xs font-semibold text-[#b34b25]">#{reservation.id}</p>
                  <p className="mt-1 text-xs text-stone-500 md:hidden">{reservation.phone}</p>
                </div>

                <div className="col-start-2 mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm font-semibold text-stone-700 md:col-start-auto md:mt-0 md:block">
                  <span className="inline-flex items-center gap-1.5">
                    <Users className="h-4 w-4 text-[#b34b25]" aria-hidden="true" />
                    {reservation.guests} personas
                  </span>
                  <span className="inline-flex items-center gap-1.5 md:mt-1 md:flex">
                    <MapPin className="h-4 w-4 text-[#b34b25]" aria-hidden="true" />
                    {reservation.area}
                  </span>
                </div>

                <div className="col-start-2 mt-3 text-sm md:col-start-auto md:mt-0">
                  <span className="inline-flex items-center gap-1.5 font-extrabold text-[#b34b25]">
                    <Utensils className="h-4 w-4" aria-hidden="true" />
                    {reservation.table}
                  </span>
                  <p className="mt-1 hidden text-xs text-stone-500 md:block">{reservation.phone}</p>
                </div>

                <div className="col-start-2 mt-3 md:col-start-auto md:mt-0">
                  <span className={`inline-flex items-center gap-1.5 border px-2.5 py-1 text-xs font-extrabold ${
                    statusStyles[reservation.status]
                  }`}>
                    {reservation.status === "cancelada" ? (
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    {statusLabels[reservation.status]}
                  </span>
                </div>

                <ChevronRight className="row-span-3 h-5 w-5 self-center text-stone-400 md:row-auto" aria-hidden="true" />
              </article>
            ))}
          </div>

          {filteredReservations.length === 0 ? (
            <div className="bg-white px-6 py-14 text-center">
              <Clock3 className="mx-auto h-7 w-7 text-[#ff5a1f]" aria-hidden="true" />
              <p className="mt-3 font-extrabold text-[#11100f]">No hay reservas en este horario</p>
              <p className="mt-1 text-sm text-stone-500">Prueba otro turno o modifica el rango seleccionado.</p>
            </div>
          ) : null}
        </div>
      </div>
    </section>
  );
}
