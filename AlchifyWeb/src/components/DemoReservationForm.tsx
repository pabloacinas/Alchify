"use client";

import { useState, type FormEvent } from "react";
import DemoFloorPlan from "./DemoFloorPlan";
import {
  addMinutes,
  demoDays,
  demoTables,
  demoTimes,
  demoZones,
  formatDemoDate,
  tableAvailable,
  tableLabels,
  type Occupation,
  type Reservation,
  type Zone,
} from "@/lib/demo-data";

export default function DemoReservationForm({
  existing,
  prefillTable,
  initialDate,
  initialTime,
  initialZone,
  bookings,
  occupations,
  onSave,
}: {
  existing?: Reservation;
  prefillTable?: number;
  initialDate: string;
  initialTime: string;
  initialZone: Zone;
  bookings: Reservation[];
  occupations: Occupation[];
  onSave: (data: Omit<Reservation, "id" | "createdAt">) => void;
}) {
  const [name, setName] = useState(existing?.name ?? "");
  const [phone, setPhone] = useState(existing?.phone ?? "");
  const [date, setDate] = useState(existing?.date ?? initialDate);
  const [time, setTime] = useState(existing?.time ?? initialTime);
  const [end, setEnd] = useState(existing?.end ?? addMinutes(initialTime, 90));
  const [people, setPeople] = useState(existing?.people ?? 2);
  const [zone, setZone] = useState<Zone>(
    existing?.zone ??
      demoTables.find((t) => t.id === prefillTable)?.zone ??
      initialZone,
  );
  const [notes, setNotes] = useState(
    existing?.notes === "Sin observaciones." ? "" : (existing?.notes ?? ""),
  );
  const [tables, setTables] = useState<number[]>(
    existing?.tables ?? (prefillTable ? [prefillTable] : []),
  );
  const unavailable = demoTables
    .filter(
      (t) =>
        !tableAvailable(
          t.id,
          date,
          time,
          end,
          bookings,
          occupations,
          existing?.id,
        ),
    )
    .map((t) => t.id);
  const capacity = demoTables
    .filter((t) => tables.includes(t.id))
    .reduce((sum, t) => sum + t.capacity, 0);
  const valid = Boolean(
    name.trim() &&
    people > 0 &&
    people <= 36 &&
    time < end &&
    tables.length &&
    capacity >= people &&
    tables.every(
      (id) =>
        !unavailable.includes(id) &&
        demoTables.find((t) => t.id === id)?.zone === zone,
    ),
  );
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!valid) return;
    onSave({
      name: name.trim(),
      phone: phone.trim() || "No indicado",
      date,
      time,
      end,
      people,
      zone,
      tables,
      status: "confirmada",
      channel: existing?.channel ?? "Sala",
      notes: notes.trim() || "Sin observaciones.",
      request: existing?.request,
    });
  }
  return (
    <form className="demo-booking-form" onSubmit={submit}>
      <p className="demo-footnote">
        Completa la reserva y selecciona las mesas directamente en el plano.
      </p>
      <div className="demo-form-grid">
        <label>
          Nombre
          <input
            required
            maxLength={80}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Nombre de ejemplo"
          />
        </label>
        <label>
          Teléfono (opcional)
          <input
            type="tel"
            maxLength={24}
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            placeholder="Teléfono de ejemplo"
          />
        </label>
        <label>
          Fecha
          <select
            value={date}
            onChange={(event) => {
              setDate(event.target.value);
              setTables([]);
            }}
          >
            {demoDays.map((d) => (
              <option key={d.date} value={d.date}>
                {formatDemoDate(d.date)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Personas
          <input
            type="number"
            min={1}
            max={36}
            required
            value={people}
            onChange={(event) => setPeople(Number(event.target.value))}
          />
        </label>
        <label>
          Llegada
          <select
            value={time}
            onChange={(event) => {
              setTime(event.target.value);
              setEnd(addMinutes(event.target.value, 90));
              setTables([]);
            }}
          >
            {demoTimes.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <label>
          Fin previsto
          <select
            value={end}
            onChange={(event) => {
              setEnd(event.target.value);
              setTables([]);
            }}
          >
            {[...demoTimes, "23:59"]
              .filter((t, index, list) => t > time && list.indexOf(t) === index)
              .map((t) => (
                <option key={t}>{t}</option>
              ))}
          </select>
        </label>
        <label className="demo-form-wide">
          Observaciones
          <textarea
            value={notes}
            maxLength={1000}
            rows={2}
            onChange={(event) => setNotes(event.target.value)}
            placeholder="Alergias, preferencias o peticiones…"
          />
        </label>
        <label className="demo-form-wide">
          Zona
          <select
            value={zone}
            onChange={(event) => {
              setZone(event.target.value as Zone);
              setTables([]);
            }}
          >
            {demoZones.map((z) => (
              <option key={z.name}>{z.name}</option>
            ))}
          </select>
        </label>
      </div>
      <DemoFloorPlan
        zone={zone}
        date={date}
        time={time}
        bookings={bookings.filter((r) => r.id !== existing?.id)}
        occupations={occupations}
        selected={tables}
        unavailable={unavailable}
        onSelect={(id) =>
          setTables(
            tables.includes(id)
              ? tables.filter((t) => t !== id)
              : [...tables, id],
          )
        }
      />
      <p className="demo-assignment" aria-live="polite">
        {tables.length
          ? `${tableLabels(tables)} · ${capacity} plazas para ${people} personas`
          : "Selecciona una o varias mesas libres."}
        {tables.length > 0 &&
          capacity < people &&
          " Faltan plazas para el grupo."}
        {tables.some((id) => unavailable.includes(id)) &&
          " La mesa no está disponible durante toda la reserva."}
      </p>
      <button className="demo-action primary" type="submit" disabled={!valid}>
        {existing?.status === "pendiente"
          ? "Aceptar solicitud y asignar mesas"
          : existing
            ? "Guardar cambios"
            : "Crear reserva"}
      </button>
      <p className="demo-footnote">
        Simulación local. Los cambios se descartan al reiniciar la demo.
      </p>
    </form>
  );
}
