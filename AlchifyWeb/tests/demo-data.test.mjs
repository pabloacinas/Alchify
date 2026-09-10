import test from "node:test";
import assert from "node:assert/strict";
import {
  DEMO_DATE,
  demoTables,
  reservations,
  tableReservation,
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
  assert.equal(tableReservation(7, DEMO_DATE, "21:30"), r);
  assert.equal(tableReservation(8, DEMO_DATE, "21:30"), r);
});
test("occupancy starts at arrival and ends at the end time", () => {
  assert.equal(tableReservation(7, DEMO_DATE, "21:00"), undefined);
  assert.equal(tableReservation(7, DEMO_DATE, "22:30")?.id, "A1204");
  assert.equal(tableReservation(7, DEMO_DATE, "23:00"), undefined);
  assert.equal(tableReservation(7, "2026-09-13", "21:30"), undefined);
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
