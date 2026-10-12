import { useEffect, useRef, useState, type ReactNode } from 'react';
import { PanResponder, View } from 'react-native';

export type FloorPlanHandleProps = {
  label: string; x: number; y: number; width: number; height: number; scale: number;
  editing: boolean; selected: boolean; disabled: boolean;
  zIndex?: number;
  resolveDrag?: (point: { x: number; y: number }) => { onSelect: () => void; onDrag: (dx: number, dy: number) => void };
  onSelect: () => void; onDrag: (dx: number, dy: number) => void;
  onNudge?: (dx: number, dy: number) => void; onDraggingChange?: (value: boolean) => void;
  children: ReactNode;
};

export default function FloorPlanHandle(props: FloorPlanHandleProps) {
  const origin = useRef<((dx: number, dy: number) => void) | null>(null);
  const latest = useRef(props);
  useEffect(() => { latest.current = props; }, [props]);
  const { editing, disabled, scale } = props;
  // These refs are read only by gesture callbacks, never while creating the responder.
  /* eslint-disable react-hooks/refs */
  const [responder] = useState(() => PanResponder.create({
    onStartShouldSetPanResponder: () => latest.current.editing && !latest.current.disabled,
    onMoveShouldSetPanResponder: () => latest.current.editing && !latest.current.disabled,
    onPanResponderGrant: (event) => {
      const current = latest.current;
      const resolved = current.resolveDrag?.({ x: current.x + event.nativeEvent.locationX / current.scale,
        y: current.y + event.nativeEvent.locationY / current.scale });
      origin.current = resolved?.onDrag ?? current.onDrag;
      (resolved?.onSelect ?? current.onSelect)(); current.onDraggingChange?.(true);
    },
    onPanResponderMove: (_, gesture) => { if (!latest.current.disabled) origin.current?.(gesture.dx / latest.current.scale, gesture.dy / latest.current.scale); },
    onPanResponderRelease: () => { origin.current = null; latest.current.onDraggingChange?.(false); },
    onPanResponderTerminate: () => { origin.current = null; latest.current.onDraggingChange?.(false); },
    onPanResponderTerminationRequest: () => false,
  }));
  /* eslint-enable react-hooks/refs */
  return <View {...responder.panHandlers} accessible={editing} accessibilityRole={editing ? 'button' : undefined}
    accessibilityLabel={props.label} accessibilityState={{ selected: props.selected, disabled }}
    pointerEvents={editing ? 'auto' : 'box-none'}
    onAccessibilityTap={() => { if (editing && !disabled) props.onSelect(); }}
    style={{ position: 'absolute', left: props.x * scale, top: props.y * scale, width: props.width, height: props.height, zIndex: props.zIndex ?? (props.selected ? 3 : 1) }}>
    {props.children}
  </View>;
}
