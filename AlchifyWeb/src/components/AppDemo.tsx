"use client";

import { useEffect, useRef, useState } from "react";
import {
  BarChart3,
  Bell,
  CalendarDays,
  Check,
  ChevronRight,
  Clock,
  LayoutGrid,
  MapPin,
  Plus,
  RotateCcw,
  Search,
  Utensils,
  Users,
  X,
} from "lucide-react";
import DemoAnalytics from "./DemoAnalytics";
import DemoFloorPlan from "./DemoFloorPlan";
import DemoMenu from "./DemoMenu";
import DemoReservationForm from "./DemoReservationForm";
import {
  DEMO_DATE,
  addMinutes,
  demoDays,
  demoTables,
  demoTimes,
  demoZones,
  formatDemoDate,
  initialOccupations,
  releaseOccupation,
  reservations,
  statusLabels,
  tableAvailable,
  tableLabels,
  tableOccupation,
  tableReservation,
  type Occupation,
  type Reservation,
  type Status,
  type Zone,
} from "@/lib/demo-data";

const views = [
  { id: "agenda", name: "Agenda", icon: CalendarDays },
  { id: "mesas", name: "Mesas", icon: LayoutGrid },
  { id: "analitica", name: "Analítica", icon: BarChart3 },
  { id: "avisos", name: "Avisos", icon: Bell },
] as const;
type View = (typeof views)[number]["id"];
type Modal = "table" | "booking" | "reserve" | "reject" | "menu" | null;

function ReservationRow({
  booking: r,
  observations = false,
  onSelect,
}: {
  booking: Reservation;
  observations?: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      className="demo-reservation"
      onClick={onSelect}
      aria-label={`Ver reserva de ${r.name}`}
    >
      <span className="reservation-time">
        {r.time}
        <small>{r.id}</small>
      </span>
      <span className="reservation-person">
        <strong>{r.name}</strong>
        <span>
          <Users size={13} />
          {r.people} personas <i>·</i>
          <MapPin size={13} />
          {r.zone}
        </span>
        {observations && (
          <small className="demo-row-observation">{r.notes}</small>
        )}
      </span>
      <span className={`demo-status status-${r.status}`}>
        {r.rejection ? "Rechazada" : statusLabels[r.status]}
      </span>
      <span className="reservation-tables">
        {tableLabels(r.tables) || "Sin mesa"}
        <small>{r.channel}</small>
      </span>
      <ChevronRight size={17} />
    </button>
  );
}

export default function AppDemo({ compact = false }: { compact?: boolean }) {
  const [view, setView] = useState<View>("mesas");
  const [bookings, setBookings] = useState<Reservation[]>(reservations);
  const [occupations, setOccupations] =
    useState<Occupation[]>(initialOccupations);
  const [date, setDate] = useState(DEMO_DATE);
  const [zone, setZone] = useState<Zone>("Planta baja");
  const [agendaZone, setAgendaZone] = useState<Zone | "Todas">("Todas");
  const [time, setTime] = useState("21:30");
  const [service, setService] = useState("Todo el día");
  const [status, setStatus] = useState<Status | "todas">("confirmada");
  const [query, setQuery] = useState("");
  const [inbox, setInbox] = useState("pendientes");
  const [modal, setModal] = useState<Modal>(null);
  const [bookingId, setBookingId] = useState<string | null>(null);
  const [tableId, setTableId] = useState<number | null>(null);
  const [duration, setDuration] = useState(60);
  const [rejection, setRejection] = useState("");
  const [message, setMessage] = useState("");
  const [savedMenu, setSavedMenu] = useState("");
  const counter = useRef(0);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (modal) dialog.current?.showModal();
    else dialog.current?.close();
  }, [modal]);
  const selectedTable = demoTables.find((t) => t.id === tableId);
  const activeBooking = tableId
    ? tableReservation(tableId, date, time, bookings)
    : undefined;
  const occupation = tableId
    ? tableOccupation(tableId, date, time, occupations)
    : undefined;
  const booking =
    modal === "table"
      ? activeBooking
      : bookings.find((r) => r.id === bookingId);
  const pendingCount = bookings.filter((r) => r.status === "pendiente").length;
  const tables = demoTables.filter((t) => t.zone === zone);
  const occupied = tables.filter(
    (t) =>
      tableReservation(t.id, date, time, bookings) ||
      tableOccupation(t.id, date, time, occupations),
  );
  const filtered = bookings
    .filter(
      (r) =>
        r.date === date &&
        (agendaZone === "Todas" || r.zone === agendaZone) &&
        (status === "todas" || r.status === status) &&
        (service === "Todo el día" ||
          (service === "Comida" ? r.time < "18:00" : r.time >= "18:00")) &&
        `${r.name} ${r.id} ${r.phone}`
          .toLocaleLowerCase("es")
          .includes(query.toLocaleLowerCase("es")),
    )
    .sort((a, b) => a.time.localeCompare(b.time));
  const notices = bookings.filter((r) =>
    inbox === "pendientes"
      ? r.request && r.status === "pendiente"
      : inbox === "historial"
        ? r.request && r.status !== "pendiente"
        : r.status !== "cancelada" && r.notes !== "Sin observaciones.",
  );
  const canOccupy = Boolean(
    tableId &&
    tableAvailable(
      tableId,
      date,
      time,
      addMinutes(time, duration),
      bookings,
      occupations,
    ),
  );
  const ViewIcon = views.find((v) => v.id === view)!.icon;
  function openBooking(r: Reservation) {
    setBookingId(r.id);
    setModal("booking");
  }
  function newReservation(prefill: number | null = null) {
    setBookingId(null);
    setTableId(prefill);
    setModal("reserve");
  }
  function updateBooking(r: Reservation, newStatus: Status, notice: string) {
    setBookings((current) =>
      current.map((item) =>
        item.id === r.id ? { ...item, status: newStatus } : item,
      ),
    );
    setMessage(notice);
    setModal(null);
  }
  function saveReservation(data: Omit<Reservation, "id" | "createdAt">) {
    if (bookingId) {
      setBookings((current) =>
        current.map((r) => (r.id === bookingId ? { ...r, ...data } : r)),
      );
      setMessage(
        "Reserva guardada. La agenda, el plano y los avisos ya reflejan el cambio.",
      );
    } else {
      counter.current += 1;
      setBookings((current) => [
        ...current,
        {
          ...data,
          id: `D${counter.current.toString().padStart(3, "0")}`,
          createdAt: DEMO_DATE,
        },
      ]);
      setMessage(
        "Reserva de ejemplo creada. Puedes encontrarla en Agenda y en su mesa.",
      );
    }
    setDate(data.date);
    setZone(data.zone);
    setTime(data.time);
    setModal(null);
  }
  function reset() {
    setBookings(reservations);
    setOccupations(initialOccupations);
    setSavedMenu("");
    setDate(DEMO_DATE);
    setTime("21:30");
    setZone("Planta baja");
    setAgendaZone("Todas");
    setQuery("");
    setStatus("confirmada");
    setService("Todo el día");
    setInbox("pendientes");
    setMessage("Demo reiniciada.");
    counter.current = 0;
    setModal(null);
  }
  function bookingDetail(r: Reservation) {
    return (
      <>
        <span className={`demo-status status-${r.status}`}>
          {r.rejection ? "Rechazada" : statusLabels[r.status]}
        </span>
        <dl className="detail-grid">
          <div>
            <dt>Fecha y horario</dt>
            <dd>
              {formatDemoDate(r.date)} · {r.time}–{r.end}
            </dd>
          </div>
          <div>
            <dt>Personas</dt>
            <dd>{r.people}</dd>
          </div>
          <div>
            <dt>Zona y mesas</dt>
            <dd>
              {r.zone} · {tableLabels(r.tables) || "Por asignar"}
            </dd>
          </div>
          <div>
            <dt>Código y origen</dt>
            <dd>
              {r.id} · {r.channel}
            </dd>
          </div>
          <div>
            <dt>Teléfono de ejemplo</dt>
            <dd>{r.phone}</dd>
          </div>
        </dl>
        <div className="detail-notes">
          <strong>Observaciones</strong>
          <p>{r.notes}</p>
          {r.rejection && <p>Motivo del rechazo: {r.rejection}</p>}
        </div>
        <div className="demo-detail-actions">
          {(r.status === "pendiente" || r.status === "confirmada") && (
            <button
              className="demo-action primary"
              onClick={() => {
                setBookingId(r.id);
                setTableId(null);
                setModal("reserve");
              }}
            >
              {r.status === "pendiente"
                ? "Aceptar y asignar mesas"
                : "Editar reserva"}
            </button>
          )}
          {r.status === "pendiente" && (
            <button
              className="demo-action"
              onClick={() => {
                setRejection("");
                setBookingId(r.id);
                setModal("reject");
              }}
            >
              Rechazar solicitud
            </button>
          )}
          {r.status === "confirmada" && (
            <>
              <button
                className="demo-action"
                onClick={() =>
                  updateBooking(
                    r,
                    "finalizada",
                    "Servicio finalizado. Todas las mesas de esta reserva están libres.",
                  )
                }
              >
                Finalizar y liberar mesas
              </button>
              <button
                className="demo-action danger"
                onClick={() =>
                  updateBooking(r, "cancelada", "Reserva cancelada en la demo.")
                }
              >
                Cancelar reserva
              </button>
            </>
          )}
        </div>
      </>
    );
  }
  return (
    <div
      className={`app-demo app-demo-current ${compact ? "app-demo-compact" : ""}`}
    >
      <div className="demo-browserbar">
        <span className="demo-window-dots" aria-hidden="true">
          <i />
          <i />
          <i />
        </span>
        <span>
          Alchify App <span className="browserbar-divider">/</span> El
          Alquimista
        </span>
        <span className="demo-readonly">
          Demo interactiva · Datos ficticios
        </span>
      </div>
      <div className="demo-workspace">
        <aside className="demo-sidebar">
          <div className="demo-brand">
            Alchi<span>fy</span>
          </div>
          <div className="demo-restaurant">
            El Alquimista<small>Tu espacio de sala</small>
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
                {id === "avisos" && pendingCount > 0 && <b>{pendingCount}</b>}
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
              <h3>{views.find((v) => v.id === view)!.name}</h3>
              <p>
                {view === "analitica"
                  ? "Actividad y carga de servicio del restaurante"
                  : view === "avisos"
                    ? "Solicitudes, historial y observaciones"
                    : `${formatDemoDate(date)} de 2026 · El Alquimista`}
              </p>
            </div>
            <span className="demo-page-icon">
              <ViewIcon size={22} />
            </span>
          </div>
          <div className="demo-utility">
            <button className="demo-action" onClick={() => setModal("menu")}>
              <Utensils size={14} /> Menú del día
              {savedMenu && <Check size={13} />}
            </button>
            <button className="demo-action" onClick={reset}>
              <RotateCcw size={14} /> Reiniciar demo
            </button>
          </div>
          {message && (
            <p className="demo-feedback" role="status">
              {message}
              <button
                aria-label="Cerrar mensaje"
                onClick={() => setMessage("")}
              >
                <X size={13} />
              </button>
            </p>
          )}
          {(view === "agenda" || view === "mesas") && (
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
          {view === "mesas" && (
            <>
              <div className="demo-table-controls">
                <label>
                  Zona
                  <select
                    value={zone}
                    onChange={(event) => setZone(event.target.value as Zone)}
                  >
                    {demoZones.map((z) => (
                      <option key={z.name}>{z.name}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Hora
                  <select
                    value={time}
                    onChange={(event) => setTime(event.target.value)}
                  >
                    {demoTimes.map((t) => (
                      <option key={t}>{t}</option>
                    ))}
                  </select>
                </label>
                <button
                  className="demo-action primary"
                  onClick={() => newReservation()}
                >
                  <Plus size={15} /> Nueva reserva
                </button>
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
                    {tables.reduce((sum, t) => sum + t.capacity, 0)}
                  </strong>{" "}
                  plazas
                </span>
              </div>
              <DemoFloorPlan
                zone={zone}
                date={date}
                time={time}
                bookings={bookings}
                occupations={occupations}
                onSelect={(id) => {
                  setTableId(id);
                  setDuration(60);
                  setModal("table");
                }}
              />
            </>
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
                  <Search size={15} />
                  <input
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder="Buscar nombre, código o teléfono"
                    aria-label="Buscar reservas"
                  />
                </label>
                <div className="demo-filter-row">
                  <label>
                    Zona
                    <select
                      value={agendaZone}
                      onChange={(event) =>
                        setAgendaZone(event.target.value as Zone | "Todas")
                      }
                    >
                      {["Todas", ...demoZones.map((z) => z.name)].map((z) => (
                        <option key={z}>{z}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Estado
                    <select
                      value={status}
                      onChange={(event) =>
                        setStatus(event.target.value as Status | "todas")
                      }
                    >
                      <option value="todas">Todos</option>
                      {Object.entries(statusLabels).map(([value, label]) => (
                        <option value={value} key={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
              </div>
              <div className="demo-agenda-summary">
                <span className="demo-count">
                  <strong>{filtered.length}</strong> reservas ·{" "}
                  <strong>
                    {filtered.reduce((sum, r) => sum + r.people, 0)}
                  </strong>{" "}
                  personas
                </span>
                <button
                  className="demo-action primary"
                  onClick={() => newReservation()}
                >
                  <Plus size={14} /> Nueva reserva
                </button>
              </div>
              <div className="demo-rows">
                {filtered.map((r) => (
                  <ReservationRow
                    key={r.id}
                    booking={r}
                    onSelect={() => openBooking(r)}
                  />
                ))}
                {!filtered.length && (
                  <div className="demo-empty">
                    No hay reservas con estos filtros.
                    <button
                      onClick={() => {
                        setStatus("todas");
                        setAgendaZone("Todas");
                        setService("Todo el día");
                        setQuery("");
                      }}
                    >
                      Quitar filtros
                    </button>
                  </div>
                )}
              </div>
            </>
          )}
          {view === "analitica" && <DemoAnalytics bookings={bookings} />}
          {view === "avisos" && (
            <>
              <div className="demo-segments" aria-label="Filtro de avisos">
                {[
                  { id: "pendientes", label: `Pendientes (${pendingCount})` },
                  { id: "historial", label: "Historial" },
                  { id: "observaciones", label: "Observaciones" },
                ].map((item) => (
                  <button
                    key={item.id}
                    aria-pressed={inbox === item.id}
                    onClick={() => setInbox(item.id)}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
              <p className="demo-callout">
                <Bell size={16} />
                {inbox === "pendientes"
                  ? "Revisa la petición y sus observaciones. Al aceptar, asigna las mesas en el plano."
                  : inbox === "observaciones"
                    ? "Peticiones y notas del cliente, a mano para el equipo de sala."
                    : "Solicitudes ya revisadas y cancelaciones del ejemplo."}
              </p>
              <div className="demo-rows">
                {notices.map((r) => (
                  <ReservationRow
                    key={r.id}
                    booking={r}
                    observations
                    onSelect={() => openBooking(r)}
                  />
                ))}
                {!notices.length && (
                  <div className="demo-empty">No hay avisos en esta vista.</div>
                )}
              </div>
            </>
          )}
          <p className="demo-bottom-note">
            Puedes probar las acciones con datos ficticios. Los cambios solo
            duran en esta demo y se descartan al reiniciarla.
          </p>
        </div>
      </div>
      <dialog
        ref={dialog}
        className={`demo-dialog ${modal === "reserve" ? "demo-dialog-wide" : ""}`}
        aria-labelledby="app-demo-detail-title"
        onCancel={() => setModal(null)}
        onClose={() => setModal(null)}
        onClick={(event) => {
          if (event.target === event.currentTarget) setModal(null);
        }}
      >
        <div className="demo-detail">
          <button
            className="detail-close"
            aria-label="Cerrar detalle"
            onClick={() => setModal(null)}
          >
            <X size={20} />
          </button>
          <span className="eyebrow">Alchify App · Simulación</span>
          <h3 id="app-demo-detail-title">
            {modal === "menu"
              ? "Menú del día"
              : modal === "reject"
                ? "Rechazar solicitud"
                : modal === "reserve"
                  ? bookingId
                    ? "Revisar reserva"
                    : "Nueva reserva"
                  : modal === "table"
                    ? `Mesa ${selectedTable?.label}`
                    : booking?.name}
          </h3>
          {modal === "table" && selectedTable && (
            <>
              <p className="demo-table-detail-meta">
                {selectedTable.zone} · {selectedTable.capacity} plazas · {time}
              </p>
              {activeBooking ? (
                <>
                  <h4 className="demo-table-booking-name">
                    {activeBooking.name}
                  </h4>
                  {bookingDetail(activeBooking)}
                </>
              ) : occupation ? (
                <>
                  <p className="demo-callout">
                    Ocupación de sala · {tableLabels(occupation.tables)} · Hasta
                    las {occupation.end}
                  </p>
                  <p className="demo-footnote">
                    Sin datos del cliente. Esta ocupación no es una reserva y no
                    se suma a Agenda ni a Analítica.
                  </p>
                  <button
                    className="demo-action primary"
                    onClick={() => {
                      setOccupations(
                        releaseOccupation(occupation.id, occupations),
                      );
                      setMessage(
                        `Ocupación de sala liberada: ${tableLabels(occupation.tables)}.`,
                      );
                      setModal(null);
                    }}
                  >
                    Liberar{" "}
                    {occupation.tables.length > 1 ? "grupo de mesas" : "mesa"}
                  </button>
                </>
              ) : (
                <>
                  <p className="detail-available">
                    <Check size={18} /> Libre a las {time}
                  </p>
                  <div className="demo-occupy-controls">
                    <label>
                      Ocupar hasta
                      <select
                        value={duration}
                        onChange={(event) =>
                          setDuration(Number(event.target.value))
                        }
                      >
                        {[30, 60, 90].map((minutes) => (
                          <option key={minutes} value={minutes}>
                            {addMinutes(time, minutes)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <button
                      className="demo-action primary"
                      disabled={!canOccupy}
                      onClick={() => {
                        counter.current += 1;
                        setOccupations([
                          ...occupations,
                          {
                            id: `O-demo-${counter.current}`,
                            date,
                            time,
                            end: addMinutes(time, duration),
                            tables: [selectedTable.id],
                          },
                        ]);
                        setMessage(
                          `${selectedTable.label} ocupada en sala hasta las ${addMinutes(time, duration)}.`,
                        );
                        setModal(null);
                      }}
                    >
                      Ocupar sin datos del cliente
                    </button>
                  </div>
                  {!canOccupy && (
                    <p className="demo-callout">
                      Hay una reserva en ese intervalo. Reduce la duración para
                      respetar la siguiente llegada.
                    </p>
                  )}
                  <button
                    className="demo-action"
                    onClick={() => newReservation(selectedTable.id)}
                  >
                    Crear una reserva en esta mesa
                  </button>
                </>
              )}
              <div className="demo-table-schedule">
                <strong>Reservas de esta mesa · {formatDemoDate(date)}</strong>
                {bookings
                  .filter(
                    (r) =>
                      r.date === date &&
                      r.tables.includes(selectedTable.id) &&
                      r.status !== "cancelada",
                  )
                  .map((r) => (
                    <button key={r.id} onClick={() => openBooking(r)}>
                      {r.time}–{r.end} · {r.name}
                      <ChevronRight size={14} />
                    </button>
                  ))}
              </div>
            </>
          )}
          {modal === "booking" && booking && bookingDetail(booking)}
          {modal === "reserve" && (
            <DemoReservationForm
              key={bookingId ?? `new-${tableId}`}
              existing={bookings.find((r) => r.id === bookingId)}
              prefillTable={tableId ?? undefined}
              initialDate={date}
              initialTime={time}
              initialZone={zone}
              bookings={bookings}
              occupations={occupations}
              onSave={saveReservation}
            />
          )}
          {modal === "reject" && booking && (
            <form
              className="demo-reject-form"
              onSubmit={(event) => {
                event.preventDefault();
                if (!rejection.trim()) return;
                setBookings(
                  bookings.map((r) =>
                    r.id === booking.id
                      ? {
                          ...r,
                          status: "cancelada",
                          rejection: rejection.trim(),
                        }
                      : r,
                  ),
                );
                setMessage(
                  "Solicitud rechazada. El motivo aparece en el historial de Avisos.",
                );
                setModal(null);
              }}
            >
              <p>
                {booking.name} · {booking.people} personas · {booking.zone}
              </p>
              <label>
                Motivo del rechazo
                <textarea
                  required
                  maxLength={1000}
                  value={rejection}
                  onChange={(event) => setRejection(event.target.value)}
                  rows={3}
                />
              </label>
              <button
                className="demo-action danger"
                disabled={!rejection.trim()}
              >
                Rechazar en la demo
              </button>
            </form>
          )}
          {modal === "menu" && (
            <DemoMenu savedMenu={savedMenu} onSave={setSavedMenu} />
          )}
        </div>
      </dialog>
    </div>
  );
}
