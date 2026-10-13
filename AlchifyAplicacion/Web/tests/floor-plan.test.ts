import { describe, expect, it } from 'vitest';
import { chairsFor, defaultChairs, floorBackgroundSize, floorBounds, floorPoint, floorPlanChanged, hasFloorOverlap, moveFloorChair, moveFloorTable, resetFloorChairs, resizeFloorBackground, rotateFloorTable, scaleFloorBackground } from '../src/lib/floor-plan';
import type { FloorPlan, Table } from '../src/types/api';

const plan: FloorPlan = { ubicacion_id: '1', version: 3, ancho: 1600, alto: 1000, tiene_fondo: false,
  posiciones: [{ pk: 1, x: 24, y: 24 }, { pk: 2, x: 250, y: 24 }] };
const tables = [{ pk: 1, id: 1, capacidad: 4 }, { pk: 2, id: 2, capacidad: 8 }] as Table[];

describe('floor plan geometry', () => {
  it('fits legacy images proportionally and changes background dimensions without moving furniture', () => {
    expect(floorBackgroundSize(plan, { width: 200, height: 100 })).toEqual({ width: 1600, height: 800 });
    expect(floorBackgroundSize(plan, { width: 100, height: 200 })).toEqual({ width: 500, height: 1000 });
    const resized = resizeFloorBackground(plan, 900.5, 600);
    expect(floorBackgroundSize(resized)).toEqual({ width: 900.5, height: 600 });
    expect(resized.posiciones).toBe(plan.posiciones);
    expect(scaleFloorBackground(plan, { width: 1500, height: 750 }, 1.1)).toMatchObject({ fondo_ancho: 1650, fondo_alto: 825 });
    expect(floorPlanChanged(plan, { ...plan, fondo_ancho: null, fondo_alto: null }, false)).toBe(false);
    expect(floorPlanChanged(plan, resized, false)).toBe(true);
    for (const size of [[0, 50], [50, Infinity], [NaN, 50], [10001, 500], [500, 10001]]) {
      expect(() => resizeFloorBackground(plan, size[0], size[1])).toThrow();
    }
  });
  it('keeps the complete table within the logical canvas and preserves other tables', () => {
    const moved = moveFloorTable(plan, 2, 8, 1800, -10);
    expect(moved.posiciones[1]).toEqual({ pk: 2, x: 1414, y: 26 });
    expect(moved.posiciones[0]).toEqual(plan.posiciones[0]);
    expect(plan.posiciones[1].x).toBe(250);
    expect(moveFloorTable(plan, 1, 4, 20, 1100).posiciones[0].y).toBe(882);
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
  it('puts five chairs on the two long sides and one end, with stable identities', () => {
    const chairs = defaultChairs(5);
    expect(chairs.map((chair) => chair.id)).toEqual([1, 2, 3, 4, 5]);
    expect(chairs.filter((chair) => chair.y === -20)).toHaveLength(2);
    expect(chairs.filter((chair) => chair.y === 112)).toHaveLength(2);
    expect(chairs[4]).toEqual({ id: 5, x: 178, y: 46 });
  });
  it('keeps custom chairs and rotation when moving and transforms them with the table', () => {
    const custom = { ...plan, posiciones: [{ pk: 1, x: 300, y: 300, rotacion: 90, sillas: defaultChairs(5) }] };
    const moved = moveFloorTable(custom, 1, 5, 400, 500).posiciones[0];
    expect(moved.sillas).toEqual(custom.posiciones[0].sillas);
    expect(moved.rotacion).toBe(90);
    expect(floorPoint(moved, 5, moved.sillas![4])).toEqual({ x: 479, y: 645 });
    expect(custom.posiciones[0].x).toBe(300);
  });
  it('constrains arbitrary rotations including all chairs at every canvas edge', () => {
    for (const angle of [-45, 0, 37, 90, 180, 270, 405]) {
      const rotated = rotateFloorTable(moveFloorTable(plan, 1, 4, 0, 0), 1, 4, angle);
      const bounds = floorBounds(rotated.posiciones[0], 4);
      expect(bounds.left).toBeGreaterThanOrEqual(-1e-7);
      expect(bounds.top).toBeGreaterThanOrEqual(-1e-7);
      expect(bounds.right).toBeLessThanOrEqual(plan.ancho);
      expect(bounds.bottom).toBeLessThanOrEqual(plan.alto);
      expect(rotated.posiciones[0].rotacion).toBeGreaterThanOrEqual(0);
      expect(rotated.posiciones[0].rotacion).toBeLessThan(360);
    }
    expect(rotateFloorTable(plan, 1, 4, NaN)).toBe(plan);
  });
  it('moves only one chair, excludes the tabletop, rejects off-canvas placement and resets the draft', () => {
    const placed = moveFloorTable(plan, 1, 4, 300, 300);
    const moved = moveFloorChair(placed, 1, 4, 1, -40, 50);
    expect(chairsFor(moved.posiciones[0], 4)[0]).toEqual({ id: 1, x: -40, y: 50 });
    expect(chairsFor(moved.posiciones[0], 4).slice(1)).toEqual(defaultChairs(4).slice(1));
    const projected = moveFloorChair(moved, 1, 4, 1, 63, 46);
    expect(chairsFor(projected.posiciones[0], 4)[0].y).toBe(-6);
    expect(moveFloorChair(moved, 1, 4, 1, -400, 0).posiciones[0]).toEqual(moved.posiciones[0]);
    const reset = resetFloorChairs(moved, 1, 4);
    expect(reset.posiciones[0].sillas).toBeNull();
    expect(chairsFor(reset.posiciones[0], 4)).toEqual(defaultChairs(4));
    expect(placed.posiciones[0].sillas).toBeUndefined();
  });
  it('detects circle-to-table and circle-to-circle overlaps separately from rotated table bodies', () => {
    const a = { pk: 1, x: 100, y: 100, sillas: [{ id: 1, x: 170, y: 46 }] };
    const b = { pk: 2, x: 270, y: 100, sillas: [] };
    expect(hasFloorOverlap([a, b], tables)).toBe(true);
    expect(hasFloorOverlap([{ ...a, sillas: [] }, b], tables)).toBe(false);
    expect(hasFloorOverlap([{ ...a, sillas: [{ id: 1, x: 180, y: 46 }] },
      { ...b, x: 310, sillas: [{ id: 1, x: -25, y: 46 }] }], tables)).toBe(true);
    expect(hasFloorOverlap([{ ...a, sillas: [{ id: 1, x: -20, y: 30 }, { id: 2, x: -20, y: 35 }] }], tables)).toBe(true);
  });
});
