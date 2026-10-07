"use client";

import { useState } from "react";
import {
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Phone,
  Users,
} from "lucide-react";
import {
  demoAnalytics,
  demoZones,
  formatDemoDate,
  type AnalyticsPeriod,
  type Reservation,
} from "@/lib/demo-data";

const metricLabels = [
  "Reservas recibidas",
  "Personas reservadas",
  "Cancelaciones",
  "Llamadas atendidas",
  "Reservas por Alchify",
];
export default function DemoAnalytics({
  bookings,
}: {
  bookings: Reservation[];
}) {
  const [period, setPeriod] = useState<AnalyticsPeriod>("semana");
  const [offset, setOffset] = useState(0);
  const data = demoAnalytics(bookings, period, offset);
  const previous = demoAnalytics(bookings, period, offset - 1);
  const people = data.scheduled.reduce((sum, r) => sum + r.people, 0);
  const maxPeople = Math.max(1, ...data.demand.map((d) => d.people));
  const minutes = data.calls.reduce((sum, c) => sum + c.minutes, 0);
  const created = data.calls.filter((c) => c.outcome === "creación").length;
  return (
    <div className="demo-analytics">
      <div className="demo-segments" aria-label="Periodo de analítica">
        {(["hoy", "semana", "mes"] as const).map((p) => (
          <button
            key={p}
            aria-pressed={period === p}
            onClick={() => {
              setPeriod(p);
              setOffset(0);
            }}
          >
            {p === "hoy" ? "Hoy" : p === "semana" ? "Semana" : "Mes"}
          </button>
        ))}
      </div>
      <div className="demo-period-nav">
        <button
          aria-label="Periodo anterior"
          disabled={offset <= -2}
          onClick={() => setOffset(offset - 1)}
        >
          <ChevronLeft size={18} />
        </button>
        <strong>
          {formatDemoDate(data.range.start)}
          {data.range.days.length > 1 &&
            ` – ${formatDemoDate(data.range.days.at(-1)!)}`}{" "}
          · 2026
        </strong>
        <button
          aria-label="Periodo siguiente"
          disabled={offset === 0}
          onClick={() => setOffset(offset + 1)}
        >
          <ChevronRight size={18} />
        </button>
      </div>
      <p className="demo-footnote">
        «Hoy» corresponde al 12 de septiembre en este ejemplo. Actividad
        registrada en el periodo seleccionado.
      </p>
      <div className="demo-kpis">
        {data.metrics.map((value, index) => (
          <div key={metricLabels[index]}>
            <span>{metricLabels[index]}</span>
            <strong>{value}</strong>
            <small>
              {value === previous.metrics[index]
                ? "Sin cambios"
                : `${value - previous.metrics[index] > 0 ? "+" : ""}${value - previous.metrics[index]}`}{" "}
              frente al periodo anterior
            </small>
          </div>
        ))}
      </div>
      <section className="demo-analytics-panel">
        <h4>
          <BarChart3 size={17} /> Carga de servicio
        </h4>
        <p>
          Reservas confirmadas o finalizadas con servicio dentro de este
          periodo.
        </p>
        <div className="demo-service-summary">
          <span>
            <strong>{data.scheduled.length}</strong> reservas
          </span>
          <span>
            <strong>{people}</strong> personas
          </span>
          <span>
            <strong>
              {data.scheduled.length
                ? (people / data.scheduled.length).toLocaleString("es-ES", {
                    maximumFractionDigits: 1,
                  })
                : 0}
            </strong>{" "}
            personas por grupo
          </span>
        </div>
        <div
          className="demo-demand-chart"
          role="img"
          aria-label={`Comensales por día: ${data.demand.map((d) => `${d.date}: ${d.people}`).join(", ")}`}
        >
          {data.demand.map((d) => (
            <div
              key={d.date}
              className="demo-demand-column"
              title={`${formatDemoDate(d.date)}: ${d.bookings} reservas, ${d.people} personas`}
            >
              <span>{d.people || ""}</span>
              <i style={{ height: `${(d.people / maxPeople) * 105}px` }} />
              <small>{Number(d.date.slice(-2))}</small>
            </div>
          ))}
        </div>
        <div className="demo-zone-breakdown">
          {demoZones.map((z) => (
            <span key={z.name}>
              {z.name}
              <strong>
                {data.scheduled
                  .filter((r) => r.zone === z.name)
                  .reduce((sum, r) => sum + r.people, 0)}{" "}
                personas
              </strong>
            </span>
          ))}
        </div>
      </section>
      <div className="demo-analytics-columns">
        <section className="demo-analytics-panel">
          <h4>
            <Users size={17} /> Origen de las reservas
          </h4>
          <p>
            Reservas recibidas en el periodo, incluido el historial de
            cancelaciones.
          </p>
          {data.channels.map((item) => (
            <div className="demo-channel-stat" key={item.channel}>
              <span>
                {item.channel === "Llamada"
                  ? "Teléfono IA"
                  : item.channel === "Sala"
                    ? "Aplicación"
                    : item.channel}
              </span>
              <strong>{item.count}</strong>
              <div>
                <i
                  style={{
                    width: `${data.received.length ? (item.count / data.received.length) * 100 : 0}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </section>
        <section className="demo-analytics-panel">
          <h4>
            <Phone size={17} /> Alchify por teléfono
          </h4>
          <p>Consultas y gestiones atendidas por el asistente.</p>
          <dl className="demo-phone-stats">
            <div>
              <dt>Minutos atendidos</dt>
              <dd>{minutes.toLocaleString("es-ES")}</dd>
            </div>
            <div>
              <dt>Conversión a reserva</dt>
              <dd>
                {data.calls.length
                  ? Math.round((created / data.calls.length) * 100)
                  : 0}
                %
              </dd>
            </div>
            <div>
              <dt>Fuera de horario</dt>
              <dd>{data.calls.filter((c) => c.outsideHours).length}</dd>
            </div>
          </dl>
          <p className="demo-phone-outcomes">
            {[
              "creación",
              "modificación",
              "cancelación",
              "transferencia",
              "consulta",
            ].map((outcome) => (
              <span key={outcome}>
                {outcome}
                <b>{data.calls.filter((c) => c.outcome === outcome).length}</b>
              </span>
            ))}
          </p>
        </section>
      </div>
    </div>
  );
}
