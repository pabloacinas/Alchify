"use client";

import { useEffect, useRef, useState } from "react";
import {
  CalendarDays,
  Inbox,
  LayoutGrid,
  Search,
  Users,
  MapPin,
  Phone,
  ArrowUpRight,
  X,
  LockKeyhole,
  ChevronRight,
  Clock,
  Check,
  Bell,
} from "lucide-react";
import {
  DEMO_DATE,
  demoDays,
  demoTables,
  formatDemoDate,
  reservations,
  statusLabels,
  tableReservation,
  type Reservation,
  type Status,
  type Zone,
} from "@/lib/demo-data";

type View = "agenda" | "bandeja" | "mesas";
const views = [
  { id: "agenda", name: "Agenda", icon: CalendarDays },
  { id: "bandeja", name: "Bandeja", icon: Inbox },
  { id: "mesas", name: "Mesas", icon: LayoutGrid },
] as const;
export default function AppDemo({ compact = false }: { compact?: boolean }) {
  const [view, setView] = useState<View>("agenda");
  const [date, setDate] = useState(DEMO_DATE);
  const [zone, setZone] = useState<Zone | "Todas">("Todas");
  const [service, setService] = useState("Todo el día");
  const [status, setStatus] = useState<Status | "todas">("confirmada");
  const [query, setQuery] = useState("");
  const [inbox, setInbox] = useState("pendientes");
  const [time, setTime] = useState("21:30");
  const [selected, setSelected] = useState<Reservation | null>(null);
  const [tableId, setTableId] = useState<number | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const selectedTable = demoTables.find((t) => t.id === tableId);
  const activeBooking = tableId
    ? tableReservation(tableId, date, time)
    : undefined;
  useEffect(() => {
    if (selected || tableId) dialog.current?.showModal();
    else dialog.current?.close();
  }, [selected, tableId]);
  function closeDetail() {
    setSelected(null);
    setTableId(null);
  }
  const filtered = reservations.filter(
    (r) =>
      r.date === date &&
      (zone === "Todas" || r.zone === zone) &&
      (status === "todas" || r.status === status) &&
      (service === "Todo el día" ||
        (service === "Comida" ? r.time < "18:00" : r.time >= "18:00")) &&
      `${r.name} ${r.id} ${r.phone}`
        .toLocaleLowerCase("es")
        .includes(query.toLocaleLowerCase("es")),
  );
  const requests = reservations.filter(
    (r) =>
      r.request &&
      (inbox === "pendientes"
        ? r.status === "pendiente"
        : r.status !== "pendiente"),
  );
  const tables = demoTables.filter((t) => zone === "Todas" || t.zone === zone);
  const occupied = tables.filter((t) => tableReservation(t.id, date, time));
  const booking = selected || activeBooking;
  function Row({ r }: { r: Reservation }) {
    return (
      <button
        className="demo-reservation"
        onClick={() => setSelected(r)}
        aria-label={`Ver reserva de ${r.name}`}
      >
        <span className="reservation-time">
          {r.time}
          <small>{view === "bandeja" ? formatDemoDate(r.date) : r.id}</small>
        </span>
        <span className="reservation-person">
          <strong>{r.name}</strong>
          <span>
            <Users size={13} />
            {r.people} personas <i>·</i>
            <MapPin size={13} />
            {r.zone}
          </span>
        </span>
        <span className={`demo-status status-${r.status}`}>
          {statusLabels[r.status]}
        </span>
        <span className="reservation-tables">
          {r.tables.length
            ? r.tables.map((t) => `M${t}`).join(" + ")
            : "Sin mesa"}
          <small>{r.channel}</small>
        </span>
        <ChevronRight size={17} />
      </button>
    );
  }
  return (
    <div className={`app-demo ${compact ? "app-demo-compact" : ""}`}>
      <div className="demo-browserbar">
        <span className="demo-window-dots" aria-hidden="true">
          <i />
          <i />
          <i />
        </span>
        <span>
          Alchify App <span className="browserbar-divider">/</span> Restaurante
          de ejemplo
        </span>
        <span className="demo-readonly">
          <LockKeyhole size={12} /> Demo · Solo lectura
        </span>
      </div>
      <div className="demo-workspace">
        <aside className="demo-sidebar">
          <div className="demo-brand">
            Alchi<span>fy</span>
          </div>
          <div className="demo-restaurant">
            Alchi Burger<small>Tu espacio de sala</small>
          </div>
          <nav aria-label="Vistas de la aplicación de ejemplo">
            {views.map(({ id, name, icon: Icon }) => (
              <button
                key={id}
                aria-pressed={view === id}
                className={view === id ? "selected" : ""}
                onClick={() => setView(id)}
              >
                <Icon size={18} />
                <span>{name}</span>
                {id === "bandeja" && (
                  <b>
                    {
                      reservations.filter((r) => r.status === "pendiente")
                        .length
                    }
                  </b>
                )}
              </button>
            ))}
          </nav>
          <div className="demo-sidebar-bottom">
            <span className="demo-avatar">A</span>
            <span>
              Equipo de sala<small>Datos de ejemplo</small>
            </span>
          </div>
        </aside>
        <div className="demo-main">
          <div className="demo-page-heading">
            <div>
              <h3>
                {view === "agenda"
                  ? "Agenda"
                  : view === "mesas"
                    ? "Mesas"
                    : "Solicitudes"}
              </h3>
              <p>
                {view === "bandeja"
                  ? "Solicitudes del restaurante"
                  : `${formatDemoDate(date)} de 2026 · Restaurante de ejemplo`}
              </p>
            </div>
            <span className="demo-page-icon">
              {view === "bandeja" ? (
                <Bell size={22} />
              ) : view === "mesas" ? (
                <LayoutGrid size={22} />
              ) : (
                <CalendarDays size={22} />
              )}
            </span>
          </div>
          {view !== "bandeja" && (
            <div className="demo-days" aria-label="Fecha de la demo">
              {demoDays.map((d) => (
                <button
                  key={d.date}
                  aria-pressed={date === d.date}
                  onClick={() => setDate(d.date)}
                >
                  <span>{d.label}</span>
                  <strong>{d.day}</strong>
                </button>
              ))}
            </div>
          )}
          {view === "agenda" && (
            <>
              <div className="demo-segments" aria-label="Servicio">
                {["Todo el día", "Comida", "Cena"].map((s) => (
                  <button
                    key={s}
                    aria-pressed={service === s}
                    onClick={() => setService(s)}
                  >
                    <Clock size={13} />
                    {s}
                  </button>
                ))}
              </div>
              <div className="demo-filters">
                <label className="demo-search">
                  <Search size={16} />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Buscar cliente o código…"
                    aria-label="Buscar reservas de ejemplo"
                  />
                </label>
                <div className="demo-filter-row">
                  <label>
                    Estado
                    <select
                      aria-label="Estado de reserva"
                      value={status}
                      onChange={(e) =>
                        setStatus(e.target.value as Status | "todas")
                      }
                    >
                      <option value="confirmada">Confirmadas</option>
                      <option value="pendiente">Pendientes</option>
                      <option value="cancelada">Canceladas</option>
                      <option value="finalizada">Finalizadas</option>
                      <option value="todas">Todas</option>
                    </select>
                  </label>
                  <label>
                    Zona
                    <select
                      aria-label="Zona de la agenda"
                      value={zone}
                      onChange={(e) =>
                        setZone(e.target.value as Zone | "Todas")
                      }
                    >
                      <option>Todas</option>
                      <option>Comedor</option>
                      <option>Terraza</option>
                    </select>
                  </label>
                </div>
              </div>
              <div className="demo-count">
                <strong>
                  {filtered
                    .filter((r) => r.status === "confirmada")
                    .reduce((n, r) => n + r.people, 0)}
                </strong>{" "}
                comensales confirmados <span>·</span>
                <strong>{filtered.length}</strong>{" "}
                {filtered.length === 1 ? "reserva" : "reservas"}
              </div>
              <div className="demo-rows">
                {filtered.map((r) => (
                  <Row key={r.id} r={r} />
                ))}
                {!filtered.length && (
                  <div className="demo-empty">
                    <Search size={28} />
                    <strong>No hay reservas con estos filtros</strong>
                    <button
                      onClick={() => {
                        setQuery("");
                        setStatus("todas");
                        setZone("Todas");
                        setService("Todo el día");
                      }}
                    >
                      Ver todas las reservas del día
                    </button>
                  </div>
                )}
              </div>
            </>
          )}
          {view === "bandeja" && (
            <>
              <div className="demo-segments">
                <button
                  aria-pressed={inbox === "pendientes"}
                  onClick={() => setInbox("pendientes")}
                >
                  Pendientes (
                  {reservations.filter((r) => r.status === "pendiente").length})
                </button>
                <button
                  aria-pressed={inbox === "historial"}
                  onClick={() => setInbox("historial")}
                >
                  Historial
                </button>
              </div>
              <p className="demo-callout">
                <Inbox size={17} />
                <span>
                  Las solicitudes pendientes no bloquean mesas ni capacidad.
                  Abre una para consultar sus datos. Alchify App reúne agenda,
                  disponibilidad y mesas; Alchify AI añade la gestión automática.
                </span>
              </p>
              <div className="demo-rows">
                {requests.map((r) => (
                  <Row key={r.id} r={r} />
                ))}
              </div>
            </>
          )}
          {view === "mesas" && (
            <>
              <div className="demo-table-controls">
                <label>
                  Zona
                  <select
                    aria-label="Zona de las mesas"
                    value={zone}
                    onChange={(e) => setZone(e.target.value as Zone | "Todas")}
                  >
                    <option>Todas</option>
                    <option>Comedor</option>
                    <option>Terraza</option>
                  </select>
                </label>
                <label>
                  Hora de consulta
                  <select
                    aria-label="Hora de las mesas"
                    value={time}
                    onChange={(e) => setTime(e.target.value)}
                  >
                    {[
                      "13:00",
                      "14:00",
                      "20:30",
                      "21:00",
                      "21:30",
                      "22:00",
                      "22:30",
                      "23:00",
                    ].map((t) => (
                      <option key={t}>{t}</option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="demo-table-metrics">
                <span>
                  <strong>{tables.length - occupied.length}</strong> libres
                </span>
                <span>
                  <strong>{occupied.length}</strong> ocupadas
                </span>
                <span>
                  <strong>
                    {tables
                      .filter((t) => !tableReservation(t.id, date, time))
                      .reduce((n, t) => n + t.capacity, 0)}
                  </strong>{" "}
                  plazas libres
                </span>
              </div>
              <div className="demo-table-grid">
                {tables.map((t) => {
                  const r = tableReservation(t.id, date, time);
                  return (
                    <button
                      key={t.id}
                      className={`demo-table ${r ? "is-occupied" : ""}`}
                      onClick={() => setTableId(t.id)}
                      aria-label={`Ver mesa ${t.id}, ${t.zone}, ${r ? "ocupada por " + r.name : "disponible"}`}
                    >
                      <span className="table-zone">{t.zone}</span>
                      <span className="table-shape">
                        <span>M{t.id}</span>
                      </span>
                      <strong>{t.capacity} plazas</strong>
                      <small>{r ? r.name : "Disponible"}</small>
                      <span className="table-state">
                        {r ? "Ocupada" : "Libre"}
                      </span>
                    </button>
                  );
                })}
              </div>
              <p className="demo-footnote">
                Consulta una mesa para ver su reserva. Las mesas M7 y M8
                comparten la reserva de Rosario a las 21:30.
              </p>
            </>
          )}
          <div className="demo-bottom-note">
            <LockKeyhole size={12} /> Explora fechas, filtros y detalles. Los
            datos de ejemplo no se pueden modificar.
          </div>
        </div>
      </div>
      <dialog
        ref={dialog}
        className="demo-dialog"
        onCancel={closeDetail}
        onClose={closeDetail}
        onClick={(e) => {
          if (e.target === e.currentTarget) closeDetail();
        }}
      >
        <div className="demo-detail">
          <button
            className="detail-close"
            aria-label="Cerrar detalle"
            onClick={closeDetail}
          >
            <X size={20} />
          </button>
          <div className="eyebrow">
            {selectedTable
              ? `Mesa ${selectedTable.id} · ${selectedTable.zone}`
              : "Detalle de reserva"}
          </div>
          <h3>{booking?.name || `Mesa ${tableId}`}</h3>
          {booking ? (
            <>
              <span className={`demo-status status-${booking.status}`}>
                {statusLabels[booking.status]}
              </span>
              <dl className="detail-grid">
                <div>
                  <dt>Fecha</dt>
                  <dd>{formatDemoDate(booking.date)}</dd>
                </div>
                <div>
                  <dt>Hora</dt>
                  <dd>{booking.time}</dd>
                </div>
                <div>
                  <dt>Comensales</dt>
                  <dd>{booking.people} personas</dd>
                </div>
                <div>
                  <dt>Zona</dt>
                  <dd>{booking.zone}</dd>
                </div>
                <div>
                  <dt>Mesas</dt>
                  <dd>
                    {booking.tables.length
                      ? booking.tables.map((t) => `M${t}`).join(" + ")
                      : "Sin asignar"}
                  </dd>
                </div>
                <div>
                  <dt>Código</dt>
                  <dd>{booking.id}</dd>
                </div>
                <div>
                  <dt>Teléfono de ejemplo</dt>
                  <dd>{booking.phone}</dd>
                </div>
                <div>
                  <dt>Origen</dt>
                  <dd>{booking.channel}</dd>
                </div>
              </dl>
              <div className="detail-notes">
                <strong>Observaciones</strong>
                <p>{booking.notes}</p>
              </div>
              {booking.status === "pendiente" && (
                <p className="demo-callout">
                  En la aplicación real puedes aceptar o rechazar esta
                  solicitud. Esta demo es de consulta.
                </p>
              )}
            </>
          ) : (
            <>
              <p className="detail-available">
                <Check size={18} /> Disponible a las {time}
              </p>
              <p>
                {selectedTable?.capacity} plazas · {formatDemoDate(date)}
              </p>
              <div className="detail-notes">
                <strong>Reservas del día</strong>
                {reservations
                  .filter(
                    (r) =>
                      r.date === date &&
                      r.status === "confirmada" &&
                      r.tables.includes(tableId || 0),
                  )
                  .map((r) => (
                    <button
                      className="table-booking-link"
                      key={r.id}
                      onClick={() => setSelected(r)}
                    >
                      {r.time} · {r.name}
                      <ArrowUpRight size={15} />
                    </button>
                  ))}
                {!reservations.some(
                  (r) =>
                    r.date === date &&
                    r.status === "confirmada" &&
                    r.tables.includes(tableId || 0),
                ) && <p>Sin reservas asignadas.</p>}
              </div>
            </>
          )}
          <p className="demo-footnote">
            <Phone size={12} /> Información ficticia · Solo lectura
          </p>
        </div>
      </dialog>
    </div>
  );
}
