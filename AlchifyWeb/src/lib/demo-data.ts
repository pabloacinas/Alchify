/** Fictional, immutable data. No demo component connects to the restaurant API. */
export type Status = "confirmada" | "pendiente" | "cancelada" | "finalizada";
export type Zone = "Comedor" | "Terraza";
export type Reservation = {
  id: string;
  name: string;
  date: string;
  time: string;
  end: string;
  people: number;
  zone: Zone;
  tables: number[];
  status: Status;
  channel: "Llamada" | "WhatsApp" | "Sala";
  notes: string;
  phone: string;
  request?: boolean;
};
export const DEMO_DATE = "2026-09-12";
export const demoDays = [
  { date: "2026-09-11", label: "Vie", day: 11 },
  { date: DEMO_DATE, label: "Sáb", day: 12 },
  { date: "2026-09-13", label: "Dom", day: 13 },
];
export const demoTables: { id: number; capacity: number; zone: Zone }[] = [
  { id: 1, capacity: 4, zone: "Comedor" },
  { id: 2, capacity: 4, zone: "Comedor" },
  { id: 3, capacity: 4, zone: "Comedor" },
  { id: 4, capacity: 4, zone: "Comedor" },
  { id: 5, capacity: 2, zone: "Comedor" },
  { id: 6, capacity: 2, zone: "Comedor" },
  { id: 7, capacity: 4, zone: "Terraza" },
  { id: 8, capacity: 2, zone: "Terraza" },
  { id: 9, capacity: 4, zone: "Terraza" },
  { id: 10, capacity: 2, zone: "Terraza" },
];
export const reservations: Reservation[] = [
  {
    id: "A1201",
    name: "Lucía Martín",
    date: DEMO_DATE,
    time: "14:00",
    end: "15:30",
    people: 4,
    zone: "Comedor",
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
    people: 2,
    zone: "Comedor",
    tables: [5],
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
    people: 4,
    zone: "Comedor",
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
    people: 6,
    zone: "Terraza",
    tables: [7, 8],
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
    people: 4,
    zone: "Comedor",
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
    people: 5,
    zone: "Comedor",
    tables: [],
    status: "pendiente",
    channel: "Llamada",
    notes: "Solicitan cenar juntos. Pendiente de revisión del equipo.",
    phone: "6•• ••• 107",
    request: true,
  },
  {
    id: "A1208",
    name: "Marta García",
    date: DEMO_DATE,
    time: "22:00",
    end: "23:30",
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
    people: 4,
    zone: "Comedor",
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
    people: 4,
    zone: "Terraza",
    tables: [9],
    status: "confirmada",
    channel: "Llamada",
    notes: "Comida familiar.",
    phone: "6•• ••• 110",
  },
];
export const statusLabels: Record<Status, string> = {
  confirmada: "Confirmada",
  pendiente: "Pendiente",
  cancelada: "Cancelada",
  finalizada: "Finalizada",
};
export function tableReservation(table: number, date: string, time: string) {
  return reservations.find(
    (r) =>
      r.status === "confirmada" &&
      r.date === date &&
      r.tables.includes(table) &&
      r.time <= time &&
      time < r.end,
  );
}
export function formatDemoDate(date: string) {
  return new Intl.DateTimeFormat("es-ES", {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  }).format(new Date(`${date}T12:00:00Z`));
}
