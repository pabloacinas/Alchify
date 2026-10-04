import { describe, expect, it } from 'vitest';
import { floorPlanChanged, hasFloorOverlap, moveFloorTable } from '../src/lib/floor-plan';
import type { FloorPlan, Table } from '../src/types/api';

const plan: FloorPlan = { ubicacion_id: '1', version: 3, ancho: 1600, alto: 1000, tiene_fondo: false,
  posiciones: [{ pk: 1, x: 24, y: 24 }, { pk: 2, x: 250, y: 24 }] };
const tables = [{ pk: 1, id: 1, capacidad: 4 }, { pk: 2, id: 2, capacidad: 8 }] as Table[];

describe('floor plan geometry', () => {
  it('keeps the complete table within the logical canvas and preserves other tables', () => {
    const moved = moveFloorTable(plan, 2, 8, 1800, -10);
    expect(moved.posiciones[1]).toEqual({ pk: 2, x: 1414, y: 0 });
    expect(moved.posiciones[0]).toEqual(plan.posiciones[0]);
    expect(plan.posiciones[1].x).toBe(250);
    expect(moveFloorTable(plan, 1, 4, 20, 1100).posiciones[0].y).toBe(908);
  });
  it('detects genuine visual overlap but permits adjacent edges', () => {
    expect(hasFloorOverlap(plan.posiciones, tables)).toBe(false);
    expect(hasFloorOverlap([{ pk: 1, x: 0, y: 0 }, { pk: 2, x: 125, y: 91 }], tables)).toBe(true);
    expect(hasFloorOverlap([{ pk: 1, x: 0, y: 0 }, { pk: 2, x: 126, y: 0 }], tables)).toBe(false);
    expect(hasFloorOverlap([{ pk: 1, x: 0, y: 0 }, { pk: 99, x: 0, y: 0 }], tables)).toBe(false);
  });
  it('recognizes geometry and image drafts while cancellation leaves the saved plan intact', () => {
    expect(floorPlanChanged(plan, { ...plan }, false)).toBe(false);
    expect(floorPlanChanged(plan, moveFloorTable(plan, 1, 4, 42, 52), false)).toBe(true);
    expect(floorPlanChanged(plan, plan, true)).toBe(true);
    expect(floorPlanChanged(plan, plan, false)).toBe(false);
  });
});
