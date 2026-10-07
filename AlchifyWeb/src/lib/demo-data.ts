/** Fictional data shared by every public demo view. No restaurant API is used. */
export type Status = "confirmada" | "pendiente" | "cancelada" | "finalizada";
export type Zone = "Planta baja" | "Planta alta" | "Terraza";
export type Reservation = {
  id: string;
  name: string;
  date: string;
  time: string;
  end: string;
  createdAt: string;
  people: number;
  zone: Zone;
  tables: number[];
  status: Status;
  channel: "Llamada" | "WhatsApp" | "Sala";
  notes: string;
  phone: string;
  request?: boolean;
  rejection?: string;
};
export type DemoTable = {
  id: number;
  label: string;
  capacity: number;
  zone: Zone;
  /** Centres and tabletop widths in the original 1448 × 1086 images. */
  x: number;
  y: number;
  width: number;
};
export type Occupation = {
  id: string;
  date: string;
  time: string;
  end: string;
  tables: number[];
};
export const DEMO_DATE = "2026-09-12";
export const demoDays = [
  { date: "2026-09-11", label: "Vie", day: 11 },
  { date: DEMO_DATE, label: "Sáb", day: 12 },
  { date: "2026-09-13", label: "Dom", day: 13 },
];
export const demoZones: { name: Zone; image: string; prefix: string }[] = [
  {
    name: "Planta baja",
    image: "/demo/floor-plans/planta-baja.png",
    prefix: "PB",
  },
  {
    name: "Planta alta",
    image: "/demo/floor-plans/planta-alta.png",
    prefix: "PA",
  },
  { name: "Terraza", image: "/demo/floor-plans/terraza.png", prefix: "T" },
];
const geometry: Record<Zone, [number, number, number, number][]> = {
  "Planta baja": [
    [740, 331, 4, 120],
    [1008, 331, 4, 120],
    [460, 548, 4, 122],
    [747, 557, 6, 188],
    [1042, 548, 4, 122],
    [572, 762, 4, 123],
    [865, 762, 4, 123],
    [1155, 762, 6, 188],
  ],
  "Planta alta": [
    [286, 306, 4, 162],
    [623, 306, 4, 162],
    [943, 306, 4, 158],
    [309, 560, 2, 144],
    [621, 560, 2, 144],
    [942, 560, 2, 144],
    [388, 782, 6, 248],
    [831, 782, 6, 248],
  ],
  Terraza: [
    [425, 475, 4, 120],
    [640, 475, 4, 120],
    [846, 475, 4, 120],
    [1046, 475, 4, 114],
    [565, 671, 6, 188],
    [905, 671, 6, 184],
    [449, 845, 2, 94],
    [663, 845, 2, 94],
    [879, 845, 2, 94],
    [1095, 845, 2, 94],
  ],
};
export const demoTables: DemoTable[] = demoZones.flatMap((zone, zoneIndex) =>
  geometry[zone.name].map(([x, y, capacity, width], index) => ({
    id: zoneIndex * 8 + index + 1,
    label: `${zone.prefix}${index + 1}`,
    capacity,
    zone: zone.name,
    x,
    y,
    width,
  })),
);
export function tableLabels(ids: number[]) {
  return ids
    .map((id) => demoTables.find((t) => t.id === id)?.label ?? "—")
    .join(" + ");
}
export const reservations: Reservation[] = [
  {
    id: "A1201",
    name: "Lucía Martín",
    date: DEMO_DATE,
    time: "14:00",
    end: "15:30",
    createdAt: "2026-09-10",
    people: 4,
    zone: "Planta baja",
    tables: [1],
    status: "finalizada",
    channel: "Sala",
    notes: "Una trona.",
    phone: "6•• ••• 101",
  },
  {
    id: "A1202",
    name: "Marcos Vega",
    date: DEMO_DATE,
    time: "20:30",
    end: "22:00",
    createdAt: DEMO_DATE,
    people: 2,
    zone: "Planta alta",
    tables: [12],
    status: "confirmada",
    channel: "Llamada",
    notes: "Sin observaciones.",
    phone: "6•• ••• 102",
  },
  {
    id: "A1203",
    name: "Ana López",
    date: DEMO_DATE,
    time: "21:00",
    end: "22:30",
    createdAt: "2026-09-11",
    people: 4,
    zone: "Planta baja",
    tables: [1],
    status: "confirmada",
    channel: "WhatsApp",
    notes: "Prefieren una mesa tranquila.",
    phone: "6•• ••• 103",
  },
  {
    id: "A1204",
    name: "Rosario Díaz",
    date: DEMO_DATE,
    time: "21:30",
    end: "23:00",
    createdAt: DEMO_DATE,
    people: 6,
    zone: "Terraza",
    tables: [17, 18],
    status: "confirmada",
    channel: "Llamada",
    notes: "Grupo de seis. Dos mesas unidas.",
    phone: "6•• ••• 104",
  },
  {
    id: "A1205",
    name: "Diego Suárez",
    date: DEMO_DATE,
    time: "22:00",
    end: "23:30",
    createdAt: "2026-09-09",
    people: 4,
    zone: "Planta baja",
    tables: [3],
    status: "confirmada",
    channel: "Sala",
    notes: "Celebración de cumpleaños.",
    phone: "6•• ••• 105",
  },
  {
    id: "A1206",
    name: "Elena Ruiz",
    date: DEMO_DATE,
    time: "21:00",
    end: "22:30",
    createdAt: DEMO_DATE,
    people: 2,
    zone: "Terraza",
    tables: [],
    status: "cancelada",
    channel: "WhatsApp",
    notes: "Cancelada a petición del cliente.",
    phone: "6•• ••• 106",
    request: true,
  },
  {
    id: "A1207",
    name: "Pablo Fernández",
    date: DEMO_DATE,
    time: "21:30",
    end: "23:00",
    createdAt: DEMO_DATE,
    people: 5,
    zone: "Planta alta",
    tables: [],
    status: "pendiente",
    channel: "Llamada",
    notes:
      "Solicitan cenar juntos. Una persona tiene alergia a los frutos secos.",
    phone: "6•• ••• 107",
    request: true,
  },
  {
    id: "A1208",
    name: "Marta García",
    date: DEMO_DATE,
    time: "22:00",
    end: "23:30",
    createdAt: DEMO_DATE,
    people: 3,
    zone: "Terraza",
    tables: [],
    status: "pendiente",
    channel: "Llamada",
    notes: "Prefieren terraza si el tiempo acompaña.",
    phone: "6•• ••• 108",
    request: true,
  },
  {
    id: "A1101",
    name: "Carmen Alonso",
    date: "2026-09-11",
    time: "14:30",
    end: "16:00",
    createdAt: "2026-09-10",
    people: 4,
    zone: "Planta baja",
    tables: [2],
    status: "finalizada",
    channel: "Sala",
    notes: "Sin observaciones.",
    phone: "6•• ••• 109",
  },
  {
    id: "A1301",
    name: "Luis Prieto",
    date: "2026-09-13",
    time: "14:00",
    end: "15:30",
    createdAt: DEMO_DATE,
    people: 4,
    zone: "Terraza",
    tables: [19],
    status: "confirmada",
    channel: "Llamada",
    notes: "Comida familiar.",
    phone: "6•• ••• 110",
  },
];
export const initialOccupations: Occupation[] = [
  { id: "O1", date: DEMO_DATE, time: "21:00", end: "22:30", tables: [8] },
  { id: "O2", date: DEMO_DATE, time: "21:00", end: "22:30", tables: [25, 26] },
];
export const statusLabels: Record<Status, string> = {
  confirmada: "Confirmada",
  pendiente: "Pendiente",
  cancelada: "Cancelada",
  finalizada: "Finalizada",
};
export function tableReservation(
  table: number,
  date: string,
  time: string,
  bookings = reservations,
) {
  return bookings.find(
    (r) =>
      r.status === "confirmada" &&
      r.date === date &&
      r.tables.includes(table) &&
      r.time <= time &&
      time < r.end,
  );
}
export function tableOccupation(
  table: number,
  date: string,
  time: string,
  occupations: Occupation[],
) {
  return occupations.find(
    (o) =>
      o.date === date &&
      o.tables.includes(table) &&
      o.time <= time &&
      time < o.end,
  );
}
/** Includes later arrivals: assignment/occupation must fit the entire interval. */
export function tableAvailable(
  table: number,
  date: string,
  start: string,
  end: string,
  bookings: Reservation[],
  occupations: Occupation[],
  exceptId?: string,
) {
  if (start >= end) return false;
  return (
    !bookings.some(
      (r) =>
        r.id !== exceptId &&
        r.status === "confirmada" &&
        r.date === date &&
        r.tables.includes(table) &&
        r.time < end &&
        start < r.end,
    ) &&
    !occupations.some(
      (o) =>
        o.date === date &&
        o.tables.includes(table) &&
        o.time < end &&
        start < o.end,
    )
  );
}
export function releaseOccupation(id: string, occupations: Occupation[]) {
  return occupations.filter((o) => o.id !== id);
}
export function addMinutes(time: string, minutes: number) {
  const [h, m] = time.split(":").map(Number);
  const total = Math.min(h * 60 + m + minutes, 23 * 60 + 59);
  return `${Math.floor(total / 60)
    .toString()
    .padStart(2, "0")}:${(total % 60).toString().padStart(2, "0")}`;
}
export function formatDemoDate(date: string) {
  return new Intl.DateTimeFormat("es-ES", {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  }).format(new Date(`${date}T12:00:00Z`));
}
export const demoTimes = Array.from({ length: 48 }, (_, i) =>
  addMinutes("12:00", i * 15),
);
export type AnalyticsPeriod = "hoy" | "semana" | "mes";
const dayString = (date: Date) => date.toISOString().slice(0, 10);
export function analyticsRange(period: AnalyticsPeriod, offset: number) {
  const start = new Date(`${DEMO_DATE}T12:00:00Z`);
  if (period === "hoy") start.setUTCDate(start.getUTCDate() + offset);
  if (period === "semana")
    start.setUTCDate(
      start.getUTCDate() - ((start.getUTCDay() + 6) % 7) + offset * 7,
    );
  if (period === "mes") {
    start.setUTCDate(1);
    start.setUTCMonth(start.getUTCMonth() + offset);
  }
  const finish = new Date(start);
  if (period === "hoy") finish.setUTCDate(finish.getUTCDate() + 1);
  if (period === "semana") finish.setUTCDate(finish.getUTCDate() + 7);
  if (period === "mes") finish.setUTCMonth(finish.getUTCMonth() + 1);
  const days: string[] = [];
  for (
    const cursor = new Date(start);
    cursor < finish;
    cursor.setUTCDate(cursor.getUTCDate() + 1)
  )
    days.push(dayString(cursor));
  return { start: dayString(start), end: dayString(finish), days };
}
/** Call examples include queries/transfers: a call is not always a booking. */
export const demoCalls = [
  {
    date: "2026-09-11",
    minutes: 3.5,
    outcome: "consulta",
    outsideHours: false,
  },
  { date: DEMO_DATE, minutes: 2.5, outcome: "creación", outsideHours: false },
  { date: DEMO_DATE, minutes: 3, outcome: "creación", outsideHours: false },
  { date: DEMO_DATE, minutes: 2, outcome: "creación", outsideHours: true },
  { date: DEMO_DATE, minutes: 1.5, outcome: "consulta", outsideHours: true },
  { date: DEMO_DATE, minutes: 2, outcome: "modificación", outsideHours: false },
  { date: DEMO_DATE, minutes: 1, outcome: "cancelación", outsideHours: false },
  {
    date: DEMO_DATE,
    minutes: 2.5,
    outcome: "transferencia",
    outsideHours: false,
  },
];
export function demoAnalytics(
  bookings: Reservation[],
  period: AnalyticsPeriod,
  offset: number,
) {
  const range = analyticsRange(period, offset);
  const within = (date: string) => range.start <= date && date < range.end;
  const received = bookings.filter(
    (r) => within(r.createdAt) && r.status !== "pendiente" && !r.rejection,
  );
  const scheduled = bookings.filter(
    (r) =>
      within(r.date) &&
      (r.status === "confirmada" || r.status === "finalizada"),
  );
  const calls = demoCalls.filter((c) => within(c.date));
  return {
    range,
    received,
    scheduled,
    calls,
    metrics: [
      received.length,
      received.reduce((sum, r) => sum + r.people, 0),
      received.filter((r) => r.status === "cancelada").length,
      calls.length,
      received.filter((r) => r.channel !== "Sala").length,
    ],
    demand: range.days.map((date) => ({
      date,
      bookings: scheduled.filter((r) => r.date === date).length,
      people: scheduled
        .filter((r) => r.date === date)
        .reduce((sum, r) => sum + r.people, 0),
    })),
    channels: (["Llamada", "WhatsApp", "Sala"] as const).map((channel) => ({
      channel,
      count: received.filter((r) => r.channel === channel).length,
    })),
  };
}
