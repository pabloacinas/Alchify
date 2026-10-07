import test from "node:test";
import assert from "node:assert/strict";
import {
  DEMO_DATE,
  demoTables,
  reservations,
  tableReservation,
  demoZones,
  initialOccupations,
  tableOccupation,
  tableAvailable,
  releaseOccupation,
  demoAnalytics,
  analyticsRange,
} from "../src/lib/demo-data.ts";

test("all assigned tables exist, match the reservation zone and seat the group", () => {
  for (const r of reservations.filter((r) => r.tables.length)) {
    const assigned = r.tables.map((id) => demoTables.find((t) => t.id === id));
    assert.ok(
      assigned.every((t) => t && t.zone === r.zone),
      r.id,
    );
    assert.ok(assigned.reduce((n, t) => n + t.capacity, 0) >= r.people, r.id);
  }
});
test("a group shares the same reservation from either joined table", () => {
  const r = reservations.find((r) => r.name === "Rosario Díaz");
  assert.equal(tableReservation(17, DEMO_DATE, "21:30"), r);
  assert.equal(tableReservation(18, DEMO_DATE, "21:30"), r);
});
test("occupancy starts at arrival and ends at the end time", () => {
  assert.equal(tableReservation(17, DEMO_DATE, "21:00"), undefined);
  assert.equal(tableReservation(17, DEMO_DATE, "22:30")?.id, "A1204");
  assert.equal(tableReservation(17, DEMO_DATE, "23:00"), undefined);
  assert.equal(tableReservation(17, "2026-09-13", "21:30"), undefined);
});
test("pending and cancelled requests never occupy a table", () => {
  for (const r of reservations.filter((r) => r.request))
    assert.deepEqual(r.tables, []);
  assert.ok(reservations.some((r) => r.request && r.status === "pendiente"));
  for (const t of demoTables) {
    const r = tableReservation(t.id, DEMO_DATE, "21:30");
    if (r) assert.equal(r.status, "confirmada");
  }
});
test("confirmed reservations do not overlap on any table", () => {
  const active = reservations.filter((r) => r.status === "confirmada");
  for (let i = 0; i < active.length; i++)
    for (let j = i + 1; j < active.length; j++) {
      const a = active[i],
        b = active[j];
      const conflict =
        a.date === b.date &&
        a.tables.some((t) => b.tables.includes(t)) &&
        a.time < b.end &&
        b.time < a.end;
      assert.equal(conflict, false, `${a.id} conflicts with ${b.id}`);
    }
});
test("reservation identifiers are unique across all demo views", () => {
  assert.equal(
    new Set(reservations.map((r) => r.id)).size,
    reservations.length,
  );
});

test("all 26 floor controls match the chairs and zone totals in the supplied plans", () => {
  const expected = [
    [4, 4, 4, 6, 4, 4, 4, 6],
    [4, 4, 4, 2, 2, 2, 6, 6],
    [4, 4, 4, 4, 6, 6, 2, 2, 2, 2],
  ];
  demoZones.forEach((zone, index) => {
    assert.deepEqual(
      demoTables.filter((t) => t.zone === zone.name).map((t) => t.capacity),
      expected[index],
    );
  });
  assert.equal(demoTables.length, 26);
  assert.equal(
    demoTables.reduce((n, t) => n + t.capacity, 0),
    102,
  );
  assert.equal(new Set(demoTables.map((t) => t.id)).size, 26);
  assert.equal(new Set(demoTables.map((t) => t.label)).size, 26);
  for (const table of demoTables) {
    assert.ok(
      table.x - table.width / 2 > 0 && table.x + table.width / 2 < 1448,
      table.label,
    );
    assert.ok(table.y > 0 && table.y < 1086, table.label);
  }
});

test("assignment considers future arrivals and half-open intervals", () => {
  assert.equal(tableReservation(3, DEMO_DATE, "21:30"), undefined);
  assert.equal(
    tableAvailable(
      3,
      DEMO_DATE,
      "21:30",
      "22:30",
      reservations,
      initialOccupations,
    ),
    false,
  );
  assert.equal(
    tableAvailable(
      3,
      DEMO_DATE,
      "21:30",
      "22:00",
      reservations,
      initialOccupations,
    ),
    true,
  );
  assert.equal(
    tableAvailable(
      3,
      DEMO_DATE,
      "23:30",
      "23:59",
      reservations,
      initialOccupations,
    ),
    true,
  );
  assert.equal(
    tableAvailable(
      3,
      DEMO_DATE,
      "22:00",
      "22:00",
      reservations,
      initialOccupations,
    ),
    false,
  );
  assert.equal(
    tableAvailable(
      1,
      DEMO_DATE,
      "21:00",
      "22:30",
      reservations,
      initialOccupations,
      "A1203",
    ),
    true,
  );
});

test("manual occupancy has no booking and releasing a group frees every member", () => {
  const group = tableOccupation(25, DEMO_DATE, "21:30", initialOccupations);
  assert.equal(
    group,
    tableOccupation(26, DEMO_DATE, "21:30", initialOccupations),
  );
  assert.equal(tableReservation(25, DEMO_DATE, "21:30"), undefined);
  assert.equal(
    tableAvailable(
      25,
      DEMO_DATE,
      "21:30",
      "22:00",
      reservations,
      initialOccupations,
    ),
    false,
  );
  const released = releaseOccupation(group.id, initialOccupations);
  for (const id of group.tables)
    assert.equal(tableOccupation(id, DEMO_DATE, "21:30", released), undefined);
  assert.equal(tableOccupation(8, DEMO_DATE, "21:30", released)?.id, "O1");
  assert.equal(tableOccupation(8, DEMO_DATE, "22:30", released), undefined);
  for (const occupation of initialOccupations)
    for (const table of occupation.tables)
      assert.equal(
        tableAvailable(
          table,
          occupation.date,
          occupation.time,
          occupation.end,
          reservations,
          [],
        ),
        true,
      );
});

test("analytics separates received activity from service date and excludes requests/occupancy", () => {
  const today = demoAnalytics(reservations, "hoy", 0);
  assert.deepEqual(today.metrics, [4, 14, 1, 7, 4]);
  assert.equal(
    today.received.some((r) => r.id === "A1301"),
    true,
  );
  assert.equal(
    today.scheduled.some((r) => r.id === "A1301"),
    false,
  );
  assert.equal(today.scheduled.length, 5);
  assert.equal(today.demand[0].people, 20);
  assert.equal(
    today.channels.reduce((n, c) => n + c.count, 0),
    today.received.length,
  );
  const accepted = reservations.map((r) =>
    r.id === "A1207" ? { ...r, status: "confirmada", tables: [15] } : r,
  );
  assert.deepEqual(demoAnalytics(accepted, "hoy", 0).metrics, [5, 19, 1, 7, 5]);
  assert.equal(demoAnalytics(accepted, "hoy", 0).demand[0].people, 25);
  const rejected = reservations.map((r) =>
    r.id === "A1207"
      ? { ...r, status: "cancelada", rejection: "Sin disponibilidad" }
      : r,
  );
  assert.deepEqual(demoAnalytics(rejected, "hoy", 0).metrics, today.metrics);
});

test("analytics periods follow calendar days, Monday-based weeks and months", () => {
  assert.deepEqual(analyticsRange("semana", 0).days, [
    "2026-09-07",
    "2026-09-08",
    "2026-09-09",
    "2026-09-10",
    "2026-09-11",
    "2026-09-12",
    "2026-09-13",
  ]);
  assert.equal(analyticsRange("mes", 0).days.length, 30);
  assert.equal(analyticsRange("mes", -1).start, "2026-08-01");
  assert.equal(analyticsRange("hoy", -1).start, "2026-09-11");
});
