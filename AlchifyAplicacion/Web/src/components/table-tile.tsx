import { Pressable, StyleSheet, Text, View } from 'react-native';

import { colors, radius, spacing, typography } from '@/theme/tokens';

type TableTileStatus = 'free' | 'occupied' | 'selected';

function widthForCapacity(capacity: number) {
  if (capacity <= 2) return 96;
  if (capacity <= 4) return 126;
  if (capacity <= 6) return 158;
  return 186;
}

function compactWidthForCapacity(capacity: number) {
  if (capacity <= 2) return 82;
  if (capacity <= 4) return 104;
  if (capacity <= 6) return 126;
  return 144;
}

export function TableTile({
  id,
  capacity,
  status,
  detail,
  disabled = false,
  onPress,
  compact = false,
}: {
  id: number;
  capacity: number;
  status: TableTileStatus;
  detail?: string;
  disabled?: boolean;
  onPress?: () => void;
  compact?: boolean;
}) {
  const selected = status === 'selected';
  const occupied = status === 'occupied';
  const statusLabel = selected ? 'Seleccionada' : occupied ? 'Ocupada' : 'Libre';

  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || !onPress}
      accessibilityRole={occupied ? 'button' : 'checkbox'}
      accessibilityState={{ checked: selected, disabled: disabled || !onPress }}
      accessibilityLabel={`Mesa ${id}, ${capacity} plazas, ${statusLabel.toLowerCase()}${detail ? `, ${detail}` : ''}`}
      style={({ pressed }) => [
        styles.tile,
        {
          width: compact ? compactWidthForCapacity(capacity) : widthForCapacity(capacity),
          minHeight: compact ? 82 : 92,
        },
        selected && styles.tileSelected,
        occupied && styles.tileOccupied,
        disabled && styles.tileDisabled,
        pressed && !disabled && styles.tilePressed,
      ]}
    >
      <View style={styles.titleRow}>
        <Text style={[styles.name, selected && styles.textSelected]}>Mesa {id}</Text>
      </View>
      <Text style={[styles.capacity, selected && styles.textSelected]}>{capacity} plazas</Text>

      <View style={styles.statusRow}>
        <View
          style={[
            styles.statusDot,
            selected ? styles.statusDotSelected : occupied ? styles.statusDotOccupied : styles.statusDotFree,
          ]}
        />
        <Text
          style={[
            styles.statusText,
            selected ? styles.textSelected : occupied ? styles.statusOccupiedText : styles.statusFreeText,
          ]}
          numberOfLines={1}
        >
          {detail || statusLabel}
        </Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tile: {
    borderRadius: radius.md,
    borderWidth: 1.5,
    borderColor: colors.line,
    backgroundColor: colors.surface,
    padding: spacing.sm + 2,
    justifyContent: 'space-between',
    gap: spacing.xs,
  },
  tileSelected: {
    backgroundColor: colors.charcoal,
    borderColor: colors.charcoal,
  },
  tileOccupied: {
    backgroundColor: colors.dangerBg,
    borderColor: colors.dangerBorder,
  },
  tileDisabled: {
    opacity: 0.58,
  },
  tilePressed: {
    transform: [{ scale: 0.985 }],
    backgroundColor: colors.surfaceHighlight,
  },
  titleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  name: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '800',
    color: colors.ink,
  },
  capacity: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    fontWeight: '600',
    color: colors.muted,
    fontVariant: ['tabular-nums'],
  },
  statusRow: {
    minWidth: 0,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
  },
  statusDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  statusDotFree: {
    backgroundColor: colors.success,
  },
  statusDotOccupied: {
    backgroundColor: colors.danger,
  },
  statusDotSelected: {
    backgroundColor: colors.primary,
  },
  statusText: {
    flex: 1,
    fontFamily: typography.fontFamily,
    fontSize: 10.5,
    fontWeight: '700',
  },
  statusFreeText: {
    color: colors.success,
  },
  statusOccupiedText: {
    color: colors.danger,
  },
  textSelected: {
    color: colors.white,
  },
});
