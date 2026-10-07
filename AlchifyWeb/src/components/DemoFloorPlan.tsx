"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { Maximize, Minus, Plus } from "lucide-react";
import {
  demoTables,
  demoZones,
  tableOccupation,
  tableReservation,
  type Occupation,
  type Reservation,
  type Zone,
} from "@/lib/demo-data";

export default function DemoFloorPlan({
  zone,
  date,
  time,
  bookings,
  occupations,
  onSelect,
  selected = [],
  unavailable = [],
}: {
  zone: Zone;
  date: string;
  time: string;
  bookings: Reservation[];
  occupations: Occupation[];
  onSelect: (id: number) => void;
  selected?: number[];
  unavailable?: number[];
}) {
  const viewport = useRef<HTMLDivElement>(null);
  const [bounds, setBounds] = useState({ width: 800, maxHeight: 620 });
  const [zoom, setZoom] = useState<"fit" | number>("fit");
  useEffect(() => {
    const node = viewport.current;
    if (!node) return;
    const observer = new ResizeObserver(([entry]) => {
      const width = entry.contentRect.width;
      const maxHeight =
        Number.parseFloat(getComputedStyle(node).maxHeight) || 620;
      setBounds((previous) =>
        previous.width === width && previous.maxHeight === maxHeight
          ? previous
          : { width, maxHeight },
      );
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  // Fit both axes, including the shorter viewport in reservation dialogs.
  const fittedWidth = Math.min(bounds.width, ((bounds.maxHeight - 4) * 4) / 3);
  const canvasWidth =
    zoom === "fit" ? fittedWidth : Math.max(fittedWidth, 1448 * zoom);
  const scale = canvasWidth / 1448;
  const floor = demoZones.find((z) => z.name === zone)!;
  const tables = demoTables.filter((t) => t.zone === zone);
  return (
    <div
      className={`demo-floor-plan ${scale < 0.32 ? "demo-floor-overview" : ""}`}
    >
      <div className="demo-floor-toolbar">
        <span className="demo-floor-legend">
          <i /> Libre <i className="occupied" /> Reserva{" "}
          <i className="manual" /> Sala
        </span>
        <div className="demo-zoom-controls" aria-label="Ampliación del plano">
          <button
            type="button"
            onClick={() => setZoom("fit")}
            aria-label="Ajustar plano completo"
          >
            <Maximize size={14} /> Ajustar
          </button>
          <button
            type="button"
            aria-label="Reducir plano"
            disabled={canvasWidth <= fittedWidth}
            onClick={() => setZoom(Math.max(fittedWidth / 1448, scale - 0.2))}
          >
            <Minus size={15} />
          </button>
          <span>{Math.round(scale * 100)}%</span>
          <button
            type="button"
            aria-label="Ampliar plano"
            disabled={scale >= 1.6}
            onClick={() => setZoom(Math.min(1.6, scale + 0.2))}
          >
            <Plus size={15} />
          </button>
        </div>
      </div>
      <div
        ref={viewport}
        className="demo-floor-viewport"
        tabIndex={0}
        role="region"
        aria-label={`Plano de ${zone}. Desplázate para explorar y pulsa una mesa.`}
      >
        <div className="demo-floor-canvas" style={{ width: canvasWidth }}>
          <Image
            src={floor.image}
            alt={`El Alquimista, ${zone}: distribución de mesas, sillas y accesos`}
            width={1448}
            height={1086}
            sizes="(max-width: 650px) 1100px, 1000px"
          />
          {tables.map((table) => {
            const booking = tableReservation(table.id, date, time, bookings);
            const occupation = tableOccupation(
              table.id,
              date,
              time,
              occupations,
            );
            const state = occupation ? "Sala" : booking ? "Ocupada" : "Libre";
            const disabled = unavailable.includes(table.id);
            return (
              <button
                key={table.id}
                type="button"
                className={`demo-floor-table ${booking ? "occupied" : ""} ${occupation ? "manual" : ""} ${selected.includes(table.id) ? "chosen" : ""}`}
                style={{
                  left: table.x * scale,
                  top: table.y * scale,
                  width: table.width * scale - 4,
                  minWidth: Math.min(44, Math.max(30, 200 * scale)),
                  minHeight: Math.min(44, Math.max(26, 150 * scale)),
                  fontSize: Math.max(10, 18 * scale),
                }}
                aria-label={`Mesa ${table.label}, ${table.capacity} plazas, ${disabled ? "no disponible en este horario" : state}${booking ? `, ${booking.name}` : ""}`}
                aria-pressed={selected.includes(table.id)}
                disabled={disabled}
                onClick={() => onSelect(table.id)}
              >
                <strong>{table.label}</strong>
                <span>
                  {table.capacity} {scale < 0.32 ? "pl." : "plazas"}
                </span>
                <small>{state}</small>
              </button>
            );
          })}
        </div>
      </div>
      <p className="demo-floor-help">
        Pulsa una mesa para ver su detalle. En móvil, desliza el plano o usa
        «Ajustar» para verlo completo.
      </p>
    </div>
  );
}
