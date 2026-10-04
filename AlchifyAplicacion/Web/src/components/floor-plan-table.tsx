import type { ReactNode } from 'react';
import { View } from 'react-native';
import type { FloorPosition } from '@/types/api';
import { TABLE_HEIGHT, tableWidth } from '@/lib/floor-plan';

export type FloorPlanTableProps = {
  position: FloorPosition;
  capacity: number;
  number: number;
  scale: number;
  editing: boolean;
  selected: boolean;
  disabled: boolean;
  onSelect: () => void;
  onMove: (x: number, y: number) => void;
  children: ReactNode;
};

// Native clients display the saved plan; editing is deliberately web desktop only.
export default function FloorPlanTable({ position, capacity, scale, children }: FloorPlanTableProps) {
  return (
    <View style={{ position: 'absolute', left: position.x * scale, top: position.y * scale,
      width: tableWidth(capacity) * scale, height: TABLE_HEIGHT * scale }}>
      <View style={{ width: tableWidth(capacity), height: TABLE_HEIGHT,
        transform: [{ scale }], transformOrigin: 'top left' }}>
        {children}
      </View>
    </View>
  );
}
