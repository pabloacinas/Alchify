import { useRef } from 'react';
import type { FloorPlanHandleProps } from './floor-plan-handle';

export default function FloorPlanHandle(props: FloorPlanHandleProps) {
  const drag = useRef<{ pointer: number; x: number; y: number; onDrag: typeof props.onDrag } | null>(null);
  const finish = () => { drag.current = null; props.onDraggingChange?.(false); };
  return <div role={props.editing ? 'button' : undefined} aria-label={props.editing ? props.label : undefined}
    aria-pressed={props.editing ? props.selected : undefined} aria-disabled={props.editing ? props.disabled : undefined}
    tabIndex={props.editing && !props.disabled ? 0 : undefined}
    style={{ position: 'absolute', left: props.x * props.scale, top: props.y * props.scale,
      width: props.width, height: props.height, zIndex: props.zIndex ?? (props.selected ? 3 : 1),
      cursor: props.editing ? props.disabled ? 'wait' : 'grab' : undefined, touchAction: props.editing ? 'none' : 'auto' }}
    onFocus={() => { if (props.editing) props.onSelect(); }}
    onPointerDown={(event) => {
      if (!props.editing || props.disabled || event.button !== 0) return;
      event.preventDefault(); event.stopPropagation(); event.currentTarget.focus();
      event.currentTarget.setPointerCapture(event.pointerId);
      const rect = event.currentTarget.getBoundingClientRect();
      const resolved = props.resolveDrag?.({ x: props.x + (event.clientX - rect.left) / props.scale,
        y: props.y + (event.clientY - rect.top) / props.scale });
      (resolved?.onSelect ?? props.onSelect)(); props.onDraggingChange?.(true);
      drag.current = { pointer: event.pointerId, x: event.clientX, y: event.clientY, onDrag: resolved?.onDrag ?? props.onDrag };
    }}
    onPointerMove={(event) => {
      const origin = drag.current;
      if (origin && !props.disabled && event.pointerId === origin.pointer)
        origin.onDrag((event.clientX - origin.x) / props.scale, (event.clientY - origin.y) / props.scale);
    }}
    onPointerUp={finish} onPointerCancel={finish} onLostPointerCapture={finish}
    onKeyDown={(event) => {
      if (!props.editing || props.disabled) return;
      const steps: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      const direction = steps[event.key];
      if (direction && props.onNudge) { event.preventDefault(); const distance = event.shiftKey ? 10 : 1; props.onNudge(direction[0] * distance, direction[1] * distance); }
    }}>
    {props.children}
  </div>;
}
