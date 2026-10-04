import type { FloorPlan, FloorPosition, Table } from '@/types/api';

export const tableWidth = (capacity: number) => capacity <= 2 ? 104 : capacity <= 4 ? 126 : capacity <= 6 ? 158 : 186;
export const TABLE_HEIGHT = 92;
export const MAX_FLOOR_IMAGE_BYTES = 5 * 1024 * 1024;

export function moveFloorTable(plan: FloorPlan, id: number, capacity: number, x: number, y: number): FloorPlan {
  return {
    ...plan,
    posiciones: plan.posiciones.map((position) => position.pk === id ? {
      pk: id, x: Math.max(0, Math.min(plan.ancho - tableWidth(capacity), x)),
      y: Math.max(0, Math.min(plan.alto - TABLE_HEIGHT, y)),
    } : position),
  };
}

export function hasFloorOverlap(positions: FloorPosition[], tables: Table[]) {
  const widths = new Map(tables.map((table) => [table.pk, tableWidth(table.capacidad)]));
  return positions.some((a, index) => positions.slice(index + 1).some((b) =>
    widths.has(a.pk) && widths.has(b.pk) &&
    a.x < b.x + widths.get(b.pk)! && a.x + widths.get(a.pk)! > b.x &&
    a.y < b.y + TABLE_HEIGHT && a.y + TABLE_HEIGHT > b.y,
  ));
}

export function floorPlanChanged(saved: FloorPlan | null, draft: FloorPlan | null, imageChanged: boolean) {
  return imageChanged || JSON.stringify(saved) !== JSON.stringify(draft);
}
