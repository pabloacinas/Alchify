import { View, Text } from 'react-native';
import type { ReactNode } from 'react';
import type { FloorPosition } from '@/types/api';
import FloorPlanHandle from '@/components/floor-plan-handle';
import { CHAIR_OFFSET, CHAIR_RADIUS, chairsFor, floorPoint, rotateDelta, tableCorners, TABLE_HEIGHT, tableWidth } from '@/lib/floor-plan';
import { colors } from '@/theme/tokens';

export type FloorPlanTableProps = {
  position: FloorPosition; capacity: number; number: number; scale: number;
  editing: boolean; selected: boolean; selectedChair?: number | null; disabled: boolean; occupiedSeats?: number;
  canvasWidth?: number; canvasHeight?: number;
  onSelect: () => void; onMove: (x: number, y: number) => void;
  onSelectChair?: (id: number) => void; onMoveChair?: (id: number, x: number, y: number) => void;
  onRotate?: (angle: number) => void; onDraggingChange?: (value: boolean) => void;
  children: ReactNode;
};

export default function FloorPlanFurniture(props: FloorPlanTableProps) {
  const { position, capacity, number, scale, editing, selected, disabled, onMove, onSelect, children } = props;
  const width = tableWidth(capacity), height = TABLE_HEIGHT;
  const corners = tableCorners(position, capacity);
  const left = Math.min(...corners.map((p) => p.x)), top = Math.min(...corners.map((p) => p.y));
  const bodyWidth = Math.max(...corners.map((p) => p.x)) - left, bodyHeight = Math.max(...corners.map((p) => p.y)) - top;
  const center = { x: position.x + width / 2, y: position.y + height / 2 };
  const move = (dx: number, dy: number) => onMove(position.x + dx, position.y + dy);
  const chairs = [...chairsFor(position, capacity)].sort((a, b) => a.id - b.id);
  const chairDrag = (chair: typeof chairs[number]) => ({
    onSelect: () => props.onSelectChair?.(chair.id),
    onDrag: (dx: number, dy: number) => {
      const delta = rotateDelta(dx, dy, -(position.rotacion ?? 0));
      props.onMoveChair?.(chair.id, chair.x + delta.x, chair.y + delta.y);
    },
  });
  const resolveChairDrag = (point: { x: number; y: number }) => {
    const closest = chairs.reduce((best, chair) => {
      const candidate = floorPoint(position, capacity, chair), previous = floorPoint(position, capacity, best);
      return Math.hypot(candidate.x - point.x, candidate.y - point.y) < Math.hypot(previous.x - point.x, previous.y - point.y) ? chair : best;
    });
    return chairDrag(closest);
  };
  const gripSize = 44;
  const targetOrigin = (point: { x: number; y: number }, target: number) => ({
    x: Math.max(0, Math.min((props.canvasWidth ?? Infinity) - target / scale, point.x - target / scale / 2)),
    y: Math.max(0, Math.min((props.canvasHeight ?? Infinity) - target / scale, point.y - target / scale / 2)),
  });
  // Keep the full touch target away from chairs even in the fitted overview.
  const gripMargin = Math.max(55, CHAIR_OFFSET + gripSize / scale);
  const gripCandidates = [{ x: width / 2, y: -gripMargin }, { x: width + gripMargin, y: height / 2 },
    { x: width / 2, y: height + gripMargin }, { x: -gripMargin, y: height / 2 }]
    .map((point) => targetOrigin(floorPoint(position, capacity, point), gripSize));
  const gripOrigin = gripCandidates.find((origin) => {
    const right = origin.x + gripSize / scale, bottom = origin.y + gripSize / scale;
    const overlapsBody = origin.x < left + bodyWidth && right > left && origin.y < top + bodyHeight && bottom > top;
    return !overlapsBody && chairs.every((chair) => {
      const point = floorPoint(position, capacity, chair);
      return point.x + CHAIR_RADIUS <= origin.x || point.x - CHAIR_RADIUS >= right
        || point.y + CHAIR_RADIUS <= origin.y || point.y - CHAIR_RADIUS >= bottom;
    });
  }) ?? gripCandidates[0];
  const grip = { x: gripOrigin.x + gripSize / scale / 2, y: gripOrigin.y + gripSize / scale / 2 };
  const rotate = (dx: number, dy: number) => {
    const startAngle = Math.atan2(grip.y - center.y, grip.x - center.x);
    const angle = (position.rotacion ?? 0) + (Math.atan2(grip.y + dy - center.y, grip.x + dx - center.x) - startAngle) * 180 / Math.PI;
    props.onRotate?.(angle);
  };
  return <>
    <FloorPlanHandle label={`Mover mesa ${number}, ${capacity} plazas`} x={left} y={top} width={bodyWidth * scale} height={bodyHeight * scale}
      scale={scale} editing={editing} disabled={disabled} selected={selected && props.selectedChair == null}
      zIndex={selected ? 2 : 1}
      onSelect={onSelect} onDrag={move} onNudge={move} onDraggingChange={props.onDraggingChange}>
      <View pointerEvents={editing ? 'none' : 'box-none'} style={{ position: 'absolute',
        left: (position.x - left) * scale, top: (position.y - top) * scale, width, height,
        transform: [{ scale }], transformOrigin: 'top left' }}>
        {children}
      </View>
      {selected && editing ? <View pointerEvents="none" style={{ position: 'absolute', left: (position.x - left) * scale,
        top: (position.y - top) * scale, width: width * scale, height: height * scale,
        borderWidth: 2, borderColor: colors.primary, borderRadius: 10, transform: [{ rotate: `${position.rotacion ?? 0}deg` }] }} /> : null}
    </FloorPlanHandle>
    {chairs.map((chair, index) => {
      const point = floorPoint(position, capacity, chair);
      const target = editing ? Math.max(44, 12 * scale) : 12 * scale;
      const origin = targetOrigin(point, target);
      const moveChair = chairDrag(chair).onDrag;
      return <FloorPlanHandle key={chair.id} label={`Silla ${chair.id} de mesa ${number}, ${index < (props.occupiedSeats ?? 0) ? 'ocupada' : 'vacía'}`}
        x={origin.x} y={origin.y} width={target} height={target} scale={scale}
        zIndex={selected && props.selectedChair === chair.id ? 4 : 3}
        editing={editing} disabled={disabled} selected={selected && props.selectedChair === chair.id}
        resolveDrag={resolveChairDrag}
        onSelect={() => props.onSelectChair?.(chair.id)} onDrag={moveChair} onNudge={moveChair} onDraggingChange={props.onDraggingChange}>
        <View pointerEvents="none" style={{ position: 'absolute', left: (point.x - origin.x - CHAIR_RADIUS) * scale,
          top: (point.y - origin.y - CHAIR_RADIUS) * scale, width: CHAIR_RADIUS * 2 * scale, height: CHAIR_RADIUS * 2 * scale,
          borderRadius: CHAIR_RADIUS * scale, backgroundColor: index < (props.occupiedSeats ?? 0) ? colors.danger : colors.white,
          borderWidth: selected && props.selectedChair === chair.id ? 2 : 1.5,
          borderColor: selected && props.selectedChair === chair.id ? colors.primary : colors.inkSecondary }} />
      </FloorPlanHandle>;
    })}
    {editing && selected ? <FloorPlanHandle label={`Girar mesa ${number}`} x={gripOrigin.x}
      y={gripOrigin.y} width={gripSize} height={gripSize} scale={scale} editing disabled={disabled} selected zIndex={5}
      onSelect={onSelect} onDrag={rotate} onNudge={(dx, dy) => props.onRotate?.((position.rotacion ?? 0) + (dx || dy) * 15)}
      onDraggingChange={props.onDraggingChange}>
      <View pointerEvents="none" style={{ margin: 8, width: 28, height: 28, borderRadius: 14, backgroundColor: colors.primary,
        alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: colors.white, fontSize: 20 }}>↻</Text></View>
    </FloorPlanHandle> : null}
  </>;
}
