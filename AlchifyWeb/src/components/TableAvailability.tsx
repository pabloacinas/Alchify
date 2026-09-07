"use client";

import React, { useState } from "react";
import {
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  LayoutGrid,
  MousePointer2,
  Users,
  Utensils,
} from "lucide-react";

type ZoneId = "interior" | "exterior" | "terrace";

type Booking = {
  name: string;
  code: string;
  start: string;
  end: string;
};

type DiningTable = {
  id: string;
  capacity: number;
  booking?: Booking;
};

const dates = [
  { weekday: "Lunes", day: 7, iso: "2026-09-07" },
  { weekday: "Martes", day: 8, iso: "2026-09-08" },
  { weekday: "Miércoles", day: 9, iso: "2026-09-09" },
];

const times = ["16:00", "16:30", "17:00", "17:30", "18:00", "18:30", "19:00", "19:30", "20:00", "20:30", "21:00", "21:30", "22:00", "22:30"];

const zones: Array<{ id: ZoneId; label: string }> = [
  { id: "interior", label: "Comedor Interior" },
  { id: "exterior", label: "Comedor Exterior" },
  { id: "terrace", label: "Terraza" },
];

const tablesByZone: Record<ZoneId, DiningTable[]> = {
  interior: [
    { id: "M01", capacity: 4, booking: { name: "Dolores Raquel", code: "687580", start: "18:30", end: "20:30" } },
    { id: "M02", capacity: 4, booking: { name: "Dolores Raquel", code: "687580", start: "18:30", end: "20:30" } },
    { id: "M03", capacity: 4, booking: { name: "Dolores Raquel", code: "687580", start: "18:30", end: "20:30" } },
    { id: "M04", capacity: 2 },
    { id: "M05", capacity: 4 },
    { id: "M06", capacity: 6, booking: { name: "Jose", code: "080274", start: "21:00", end: "23:00" } },
  ],
  exterior: [
    { id: "M11", capacity: 2 },
    { id: "M12", capacity: 4, booking: { name: "Marcos García", code: "080286", start: "14:30", end: "16:30" } },
    { id: "M13", capacity: 4 },
    { id: "M14", capacity: 6, booking: { name: "Irene Suárez", code: "080302", start: "20:00", end: "22:00" } },
    { id: "M15", capacity: 2 },
  ],
  terrace: [
    { id: "M21", capacity: 6, booking: { name: "Jose", code: "080274", start: "21:00", end: "23:00" } },
    { id: "M22", capacity: 4 },
    { id: "M23", capacity: 4, booking: { name: "Daniel Álvarez", code: "080297", start: "22:00", end: "23:30" } },
    { id: "M24", capacity: 4, booking: { name: "Daniel Álvarez", code: "080297", start: "22:00", end: "23:30" } },
    { id: "M25", capacity: 2 },
  ],
};

function toMinutes(time: string) {
  const [hours, minutes] = time.split(":").map(Number);
  return hours * 60 + minutes;
}

function isOccupied(table: DiningTable, selectedTime: string) {
  if (!table.booking) return false;
  const selected = toMinutes(selectedTime);
  return selected >= toMinutes(table.booking.start) && selected < toMinutes(table.booking.end);
}

export default function TableAvailability() {
  const [dateIndex, setDateIndex] = useState(1);
  const [zone, setZone] = useState<ZoneId>("interior");
  const [selectedTime, setSelectedTime] = useState("18:30");
  const [selectedTables, setSelectedTables] = useState<string[]>([]);

  const tables = tablesByZone[zone];
  const occupiedCount = tables.filter((table) => isOccupied(table, selectedTime)).length;
  const freeTables = tables.length - occupiedCount;
  const freeSeats = tables.reduce(
    (total, table) => total + (isOccupied(table, selectedTime) ? 0 : table.capacity),
    0,
  );

  const changeZone = (nextZone: ZoneId) => {
    setZone(nextZone);
    setSelectedTables([]);
  };

  const toggleTable = (table: DiningTable) => {
    if (isOccupied(table, selectedTime)) return;
    setSelectedTables((current) =>
      current.includes(table.id)
        ? current.filter((tableId) => tableId !== table.id)
        : [...current, table.id],
    );
  };

  return (
    <section id="mesas" className="border-b-2 border-[#11100f] bg-[#11100f] py-24 text-white sm:py-32">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-12 grid gap-6 border-b border-white/25 pb-10 lg:grid-cols-[1fr_420px] lg:items-end">
          <h2 className="max-w-3xl font-['Outfit'] text-4xl font-extrabold leading-[0.95] tracking-[-0.05em] text-white sm:text-6xl">
            El plano de tu sala, <span className="text-[#ff5a1f]">en tiempo real.</span>
          </h2>
          <p className="max-w-xl text-base leading-relaxed text-white/65 lg:justify-self-end">
            Consulta la ocupación por zona y hora, identifica huecos disponibles y prepara una reserva desde una única vista.
          </p>
        </div>

        <div className="overflow-hidden border-2 border-white bg-[#fffaf3] text-[#11100f]">
          <header className="flex flex-col gap-4 border-b-2 border-[#11100f] bg-white p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
            <div>
              <div className="flex items-center gap-2">
                <LayoutGrid className="h-5 w-5 text-[#ff5a1f]" aria-hidden="true" />
                <h3 className="font-['Outfit'] text-xl font-extrabold">Mesas</h3>
              </div>
              <p className="mt-1 text-xs font-medium text-stone-500">Ocupación y disponibilidad del plano de sala</p>
            </div>

            <div className="flex items-center justify-between border-2 border-[#11100f] bg-[#fffaf3] sm:min-w-[330px]">
              <button
                type="button"
                onClick={() => setDateIndex((current) => Math.max(0, current - 1))}
                disabled={dateIndex === 0}
                className="grid h-12 w-12 place-items-center border-r-2 border-[#11100f] hover:bg-[#ff5a1f] disabled:cursor-not-allowed disabled:opacity-25"
                aria-label="Día anterior"
              >
                <ChevronLeft className="h-5 w-5" />
              </button>
              <div className="px-3 text-center">
                <p className="text-sm font-extrabold">{dates[dateIndex].weekday}, {dates[dateIndex].day} de septiembre</p>
                <p className="text-[10px] font-bold tracking-[0.12em] text-stone-500">{dates[dateIndex].iso}</p>
              </div>
              <button
                type="button"
                onClick={() => setDateIndex((current) => Math.min(dates.length - 1, current + 1))}
                disabled={dateIndex === dates.length - 1}
                className="grid h-12 w-12 place-items-center border-l-2 border-[#11100f] hover:bg-[#ff5a1f] disabled:cursor-not-allowed disabled:opacity-25"
                aria-label="Día siguiente"
              >
                <ChevronRight className="h-5 w-5" />
              </button>
            </div>
          </header>

          <div className="border-b-2 border-[#11100f] p-3 sm:p-4">
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              {zones.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => changeZone(item.id)}
                  aria-pressed={zone === item.id}
                  className={`min-h-12 border-2 border-[#11100f] px-3 py-2 text-sm font-extrabold transition-colors ${
                    zone === item.id ? "bg-[#11100f] text-white" : "bg-white hover:bg-[#f2ece2]"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <div className="border-b-2 border-[#11100f] bg-[#f2ece2] py-4">
            <div className="flex items-center justify-between px-4 pb-3">
              <span className="text-[11px] font-extrabold uppercase tracking-[0.12em]">Hora de consulta</span>
              <span className="text-xs font-bold text-[#b34b25]">Estado a las {selectedTime}</span>
            </div>
            <div className="flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:thin]">
              {times.map((time) => (
                <button
                  key={time}
                  type="button"
                  onClick={() => {
                    setSelectedTime(time);
                    setSelectedTables([]);
                  }}
                  aria-pressed={selectedTime === time}
                  className={`h-11 min-w-[66px] shrink-0 border-2 border-[#11100f] px-3 text-sm font-extrabold transition-colors ${
                    selectedTime === time ? "bg-[#ff5a1f]" : "bg-white hover:bg-[#fffaf3]"
                  }`}
                >
                  {time}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-3 divide-x-2 divide-[#11100f] border-b-2 border-[#11100f] bg-white">
            <div className="p-3 text-center sm:p-4">
              <p className="font-['Outfit'] text-2xl font-extrabold text-[#28725b]">{freeTables}</p>
              <p className="text-[10px] font-bold uppercase tracking-[0.08em] text-stone-500">Mesas libres</p>
            </div>
            <div className="p-3 text-center sm:p-4">
              <p className="font-['Outfit'] text-2xl font-extrabold text-[#a23928]">{occupiedCount}</p>
              <p className="text-[10px] font-bold uppercase tracking-[0.08em] text-stone-500">Ocupadas</p>
            </div>
            <div className="p-3 text-center sm:p-4">
              <p className="font-['Outfit'] text-2xl font-extrabold text-[#b34b25]">{freeSeats}</p>
              <p className="text-[10px] font-bold uppercase tracking-[0.08em] text-stone-500">Plazas libres</p>
            </div>
          </div>

          <div className="flex items-start gap-2 border-b-2 border-[#11100f] bg-[#fff0e8] px-4 py-3 text-xs font-semibold text-stone-700">
            <MousePointer2 className="mt-0.5 h-4 w-4 shrink-0 text-[#b34b25]" aria-hidden="true" />
            <p>Selecciona mesas disponibles. Las ocupadas muestran la reserva asignada en esa franja.</p>
          </div>

          <div className="p-4 sm:p-6">
            <div className="mb-5 flex flex-col gap-2 border-b-2 border-[#11100f] pb-4 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <h4 className="font-['Outfit'] text-xl font-extrabold">{zones.find((item) => item.id === zone)?.label}</h4>
                <p className="text-xs text-stone-500">Estado a las {selectedTime} · {dates[dateIndex].weekday}, {dates[dateIndex].day} de septiembre</p>
              </div>
              <div className="flex flex-wrap gap-3 text-[10px] font-bold uppercase tracking-[0.06em]">
                <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 bg-[#dff1e9]" /> Disponible</span>
                <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 bg-[#f6d7d1]" /> Ocupada</span>
                <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 bg-[#ff5a1f]" /> Elegida</span>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {tables.map((table) => {
                const occupied = isOccupied(table, selectedTime);
                const selected = selectedTables.includes(table.id);
                return (
                  <button
                    key={table.id}
                    type="button"
                    onClick={() => toggleTable(table)}
                    aria-pressed={selected}
                    disabled={occupied}
                    className={`min-h-[142px] border-2 p-3 text-left transition-transform enabled:hover:-translate-y-0.5 ${
                      occupied
                        ? "cursor-default border-[#a23928] bg-[#f6d7d1]"
                        : selected
                          ? "border-[#11100f] bg-[#ff5a1f]"
                          : "border-[#11100f] bg-white hover:bg-[#e9f5ef]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-['Outfit'] text-lg font-extrabold">{table.id}</span>
                      <span className="text-[10px] font-bold text-stone-500">{table.capacity} plazas</span>
                    </div>

                    {occupied && table.booking ? (
                      <div className="mt-5">
                        <p className="truncate text-xs font-extrabold text-[#8b2d20]">{table.booking.name}</p>
                        <p className="mt-1 text-[10px] font-semibold text-[#8b2d20]">#{table.booking.code}</p>
                        <p className="mt-1 text-[10px] font-bold text-[#8b2d20]">{table.booking.start}–{table.booking.end}</p>
                      </div>
                    ) : (
                      <div className="mt-7">
                        <p className="flex items-center gap-1.5 text-xs font-extrabold text-[#28725b]">
                          {selected ? <CheckCircle2 className="h-4 w-4 text-[#11100f]" /> : <span className="h-2 w-2 bg-[#28725b]" />}
                          {selected ? "Elegida" : "Disponible"}
                        </p>
                        <p className="mt-2 flex items-center gap-1 text-[10px] font-semibold text-stone-500">
                          <Users className="h-3 w-3" /> Hasta {table.capacity}
                        </p>
                      </div>
                    )}
                  </button>
                );
              })}
            </div>

            {selectedTables.length > 0 ? (
              <div className="mt-4 flex flex-col gap-3 border-2 border-[#11100f] bg-[#11100f] p-4 text-white sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="text-xs font-bold uppercase tracking-[0.1em] text-[#ff5a1f]">Preselección</p>
                  <p className="mt-1 font-extrabold">Mesas {selectedTables.join(", ")} · {selectedTime}</p>
                </div>
                <span className="inline-flex items-center gap-2 text-sm font-bold">
                  <Utensils className="h-4 w-4 text-[#ff5a1f]" />
                  Lista para preparar la reserva
                </span>
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </section>
  );
}
