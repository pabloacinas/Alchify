import type { FloorChair, FloorPlan, FloorPosition, Table } from '@/types/api';

export const tableWidth = (capacity: number) => capacity <= 2 ? 104 : capacity <= 4 ? 126 : capacity <= 6 ? 158 : 186;
export const TABLE_HEIGHT = 92;
export const CHAIR_RADIUS = 6;
export const CHAIR_OFFSET = 20;
export const MAX_FLOOR_IMAGE_BYTES = 5 * 1024 * 1024;
export const normalizeRotation = (angle: number) => ((angle % 360) + 360) % 360;

export function floorBackgroundSize(plan: FloorPlan, natural?: { width: number; height: number } | null) {
  if (plan.fondo_ancho != null && plan.fondo_alto != null) return { width: plan.fondo_ancho, height: plan.fondo_alto };
  if (natural && natural.width > 0 && natural.height > 0) {
    const fit = Math.min(plan.ancho / natural.width, plan.alto / natural.height);
    return { width: natural.width * fit, height: natural.height * fit };
  }
  return { width: plan.ancho, height: plan.alto };
}

export function resizeFloorBackground(plan: FloorPlan, width: number, height: number): FloorPlan {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width < 1 || height < 1 || width > plan.ancho || height > plan.alto) {
    throw new Error(`Introduce un ancho entre 1 y ${plan.ancho} y un alto entre 1 y ${plan.alto}.`);
  }
  return { ...plan, fondo_ancho: width, fondo_alto: height };
}

export function scaleFloorBackground(plan: FloorPlan, size: { width: number; height: number }, factor: number): FloorPlan {
  const bounded = Math.max(1 / Math.min(size.width, size.height), Math.min(factor, plan.ancho / size.width, plan.alto / size.height));
  return resizeFloorBackground(plan, Math.min(plan.ancho, Math.round(size.width * bounded * 100) / 100),
    Math.min(plan.alto, Math.round(size.height * bounded * 100) / 100));
}

export function defaultChairs(capacity: number): FloorChair[] {
  const pairs = Math.floor(capacity / 2);
  const chairs: FloorChair[] = [];
  [-CHAIR_OFFSET, TABLE_HEIGHT + CHAIR_OFFSET].forEach((y, side) => {
    for (let i = 0; i < pairs; i++) chairs.push({ id: side * pairs + i + 1, x: tableWidth(capacity) * (i + 1) / (pairs + 1), y });
  });
  if (capacity % 2) chairs.push({ id: capacity, x: tableWidth(capacity) + CHAIR_OFFSET, y: TABLE_HEIGHT / 2 });
  return chairs;
}

export const chairsFor = (position: FloorPosition, capacity: number) => position.sillas ?? defaultChairs(capacity);

export function rotateDelta(x: number, y: number, degrees: number) {
  const radians = degrees * Math.PI / 180;
  return { x: x * Math.cos(radians) - y * Math.sin(radians), y: x * Math.sin(radians) + y * Math.cos(radians) };
}

export function floorPoint(position: FloorPosition, capacity: number, point: { x: number; y: number }) {
  const cx = tableWidth(capacity) / 2, cy = TABLE_HEIGHT / 2;
  const rotated = rotateDelta(point.x - cx, point.y - cy, position.rotacion ?? 0);
  return { x: position.x + cx + rotated.x, y: position.y + cy + rotated.y };
}

export function tableCorners(position: FloorPosition, capacity: number) {
  const width = tableWidth(capacity);
  return [{ x: 0, y: 0 }, { x: width, y: 0 }, { x: width, y: TABLE_HEIGHT }, { x: 0, y: TABLE_HEIGHT }]
    .map((point) => floorPoint(position, capacity, point));
}

export function floorBounds(position: FloorPosition, capacity: number) {
  const points = tableCorners(position, capacity);
  chairsFor(position, capacity).forEach((chair) => {
    const point = floorPoint(position, capacity, chair);
    points.push({ x: point.x - CHAIR_RADIUS, y: point.y - CHAIR_RADIUS }, { x: point.x + CHAIR_RADIUS, y: point.y + CHAIR_RADIUS });
  });
  return { left: Math.min(...points.map((p) => p.x)), top: Math.min(...points.map((p) => p.y)),
    right: Math.max(...points.map((p) => p.x)), bottom: Math.max(...points.map((p) => p.y)) };
}

function fitPosition(plan: FloorPlan, position: FloorPosition, capacity: number): FloorPosition | null {
  const bounds = floorBounds({ ...position, x: 0, y: 0 }, capacity);
  const minX = Math.max(0, -bounds.left), minY = Math.max(0, -bounds.top);
  const maxX = plan.ancho - bounds.right, maxY = plan.alto - bounds.bottom;
  if (minX > maxX || minY > maxY) return null;
  return { ...position, x: Math.max(minX, Math.min(maxX, position.x)), y: Math.max(minY, Math.min(maxY, position.y)) };
}

function updatePosition(plan: FloorPlan, id: number, update: (position: FloorPosition) => FloorPosition | null) {
  return { ...plan, posiciones: plan.posiciones.map((position) => position.pk === id ? update(position) ?? position : position) };
}

export function moveFloorTable(plan: FloorPlan, id: number, capacity: number, x: number, y: number): FloorPlan {
  return updatePosition(plan, id, (position) => fitPosition(plan, { ...position, x, y }, capacity));
}

export function rotateFloorTable(plan: FloorPlan, id: number, capacity: number, rotation: number) {
  if (!Number.isFinite(rotation)) return plan;
  return updatePosition(plan, id, (position) => fitPosition(plan, { ...position, rotacion: normalizeRotation(rotation) }, capacity));
}

export function resetFloorChairs(plan: FloorPlan, id: number, capacity: number) {
  return updatePosition(plan, id, (position) => fitPosition(plan, { ...position, sillas: null }, capacity));
}

export function outsideTable(point: { x: number; y: number }, capacity: number) {
  const width = tableWidth(capacity);
  const nearest = { x: Math.min(width, Math.max(0, point.x)), y: Math.min(TABLE_HEIGHT, Math.max(0, point.y)) };
  const dx = point.x - nearest.x, dy = point.y - nearest.y;
  if (dx * dx + dy * dy >= CHAIR_RADIUS * CHAIR_RADIUS) return point;
  const candidates = [{ x: -CHAIR_RADIUS, y: point.y }, { x: width + CHAIR_RADIUS, y: point.y },
    { x: point.x, y: -CHAIR_RADIUS }, { x: point.x, y: TABLE_HEIGHT + CHAIR_RADIUS }];
  return candidates.sort((a, b) => Math.hypot(a.x - point.x, a.y - point.y) - Math.hypot(b.x - point.x, b.y - point.y))[0];
}

export function moveFloorChair(plan: FloorPlan, id: number, capacity: number, chairId: number, x: number, y: number) {
  return updatePosition(plan, id, (position) => {
    const point = outsideTable({ x, y }, capacity);
    const next = { ...position, sillas: chairsFor(position, capacity).map((chair) => chair.id === chairId ? { ...chair, ...point } : chair) };
    const bounds = floorBounds(next, capacity);
    return bounds.left >= -1e-7 && bounds.top >= -1e-7 && bounds.right <= plan.ancho + 1e-7 && bounds.bottom <= plan.alto + 1e-7 ? next : position;
  });
}

function polygonsOverlap(a: { x: number; y: number }[], b: { x: number; y: number }[]) {
  return [...a, ...b].every((point, i, points) => {
    const next = i === 3 ? points[0] : i === 7 ? points[4] : points[i + 1];
    const axis = { x: -(next.y - point.y), y: next.x - point.x };
    const projections = (polygon: typeof a) => polygon.map((p) => p.x * axis.x + p.y * axis.y);
    const pa = projections(a), pb = projections(b);
    return Math.min(...pa) < Math.max(...pb) - 1e-7 && Math.max(...pa) > Math.min(...pb) + 1e-7;
  });
}

function circleOnTable(circle: { x: number; y: number }, position: FloorPosition, capacity: number) {
  const center = { x: position.x + tableWidth(capacity) / 2, y: position.y + TABLE_HEIGHT / 2 };
  const local = rotateDelta(circle.x - center.x, circle.y - center.y, -(position.rotacion ?? 0));
  const dx = Math.max(0, Math.abs(local.x) - tableWidth(capacity) / 2);
  const dy = Math.max(0, Math.abs(local.y) - TABLE_HEIGHT / 2);
  return dx * dx + dy * dy < CHAIR_RADIUS * CHAIR_RADIUS - 1e-7;
}

export function hasFloorOverlap(positions: FloorPosition[], tables: Table[]) {
  const capacities = new Map(tables.map((table) => [table.pk, table.capacidad]));
  if (positions.some((position) => {
    const capacity = capacities.get(position.pk);
    if (!capacity) return false;
    const chairs = chairsFor(position, capacity);
    return chairs.some((chair, index) => chairs.slice(index + 1).some((other) =>
      Math.hypot(chair.x - other.x, chair.y - other.y) < CHAIR_RADIUS * 2 - 1e-7));
  })) return true;
  return positions.some((a, index) => positions.slice(index + 1).some((b) => {
    const ca = capacities.get(a.pk), cb = capacities.get(b.pk);
    if (!ca || !cb) return false;
    if (polygonsOverlap(tableCorners(a, ca), tableCorners(b, cb))) return true;
    const chairsA = chairsFor(a, ca).map((chair) => floorPoint(a, ca, chair));
    const chairsB = chairsFor(b, cb).map((chair) => floorPoint(b, cb, chair));
    return chairsA.some((chair) => circleOnTable(chair, b, cb)) || chairsB.some((chair) => circleOnTable(chair, a, ca))
      || chairsA.some((chair) => chairsB.some((other) => Math.hypot(chair.x - other.x, chair.y - other.y) < CHAIR_RADIUS * 2 - 1e-7));
  }));
}

export function floorPlanChanged(saved: FloorPlan | null, draft: FloorPlan | null, imageChanged: boolean) {
  const comparable = (plan: FloorPlan | null) => plan && { ...plan, fondo_ancho: plan.fondo_ancho ?? null, fondo_alto: plan.fondo_alto ?? null };
  return imageChanged || JSON.stringify(comparable(saved)) !== JSON.stringify(comparable(draft));
}
