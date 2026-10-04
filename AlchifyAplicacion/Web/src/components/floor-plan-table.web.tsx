import { useRef } from 'react';
import type { FloorPlanTableProps } from './floor-plan-table';
import { TABLE_HEIGHT, tableWidth } from '@/lib/floor-plan';
import { colors } from '@/theme/tokens';

export default function FloorPlanTable({ position, capacity, number, scale, editing, selected, disabled, onSelect, onMove, children }: FloorPlanTableProps) {
  const drag = useRef<{ pointer: number; clientX: number; clientY: number; x: number; y: number } | null>(null);
  return (
    <div
      role={editing ? 'button' : undefined}
      aria-label={editing ? `Mover mesa ${number}, ${capacity} plazas. Usa el ratón o las flechas del teclado.` : undefined}
      aria-pressed={editing ? selected : undefined}
      aria-disabled={editing ? disabled : undefined}
      tabIndex={editing && !disabled ? 0 : undefined}
      style={{ position: 'absolute', left: position.x * scale, top: position.y * scale,
        width: tableWidth(capacity), height: TABLE_HEIGHT, transform: `scale(${scale})`, transformOrigin: 'top left',
        outline: selected && editing ? `3px solid ${colors.primary}` : undefined, outlineOffset: 3,
        borderRadius: 10, cursor: editing ? disabled ? 'wait' : 'grab' : undefined,
        touchAction: editing ? 'none' : 'auto', zIndex: selected && editing ? 2 : 1 }}
      onFocus={() => { if (editing) onSelect(); }}
      onPointerDown={(event) => {
        if (!editing || disabled || event.pointerType !== 'mouse' || event.button !== 0) return;
        event.preventDefault();
        event.currentTarget.focus();
        event.currentTarget.setPointerCapture(event.pointerId);
        onSelect();
        drag.current = { pointer: event.pointerId, clientX: event.clientX, clientY: event.clientY, x: position.x, y: position.y };
      }}
      onPointerMove={(event) => {
        const origin = drag.current;
        if (!origin || disabled || event.pointerId !== origin.pointer) return;
        onMove(origin.x + (event.clientX - origin.clientX) / scale, origin.y + (event.clientY - origin.clientY) / scale);
      }}
      onPointerUp={() => { drag.current = null; }}
      onPointerCancel={() => { drag.current = null; }}
      onLostPointerCapture={() => { drag.current = null; }}
      onKeyDown={(event) => {
        if (!editing || disabled) return;
        const steps: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
        const direction = steps[event.key];
        if (direction) {
          event.preventDefault();
          const distance = event.shiftKey ? 10 : 1;
          onMove(position.x + direction[0] * distance, position.y + direction[1] * distance);
        }
      }}
    >
      <div style={{ pointerEvents: editing ? 'none' : undefined }}>{children}</div>
    </div>
  );
}
