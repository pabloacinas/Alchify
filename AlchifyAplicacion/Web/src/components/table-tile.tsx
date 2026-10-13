import { Pressable, StyleSheet, Text, View } from 'react-native';

import { colors, radius, spacing, typography } from '@/theme/tokens';
import { tableWidth } from '@/lib/floor-plan';

type TableTileStatus = 'free' | 'occupied' | 'unavailable' | 'selected';

type ReservationDetail = {
  time: string;
  name: string;
};

function compactTimeInterval(value: string) {
  return value.replace(/\s*–\s*/g, '–');
}

// Manual assignment uses the same sizing as the main Mesas view so table
// names remain readable in both screens.
function compactWidthForCapacity(capacity: number) {
  if (capacity <= 2) return 104;
  if (capacity <= 4) return 126;
  if (capacity <= 6) return 148;
  return 172;
}

export function TableTile({
  id,
  capacity,
  status,
  detail,
  reservation,
  disabled = false,
  onPress,
  compact = false,
  namePrefix = 'Mesa ',
  floorRotation,
}: {
  id: number;
  capacity: number;
  status: TableTileStatus;
  detail?: string;
  reservation?: ReservationDetail;
  disabled?: boolean;
  onPress?: () => void;
  compact?: boolean;
  namePrefix?: string;
  floorRotation?: number;
}) {
  const selected = status === 'selected';
  const occupied = status === 'occupied';
  const unavailable = status === 'unavailable';
  const statusLabel = selected
    ? 'Seleccionada'
    : occupied
      ? 'Ocupada ahora'
      : unavailable
        ? 'Fuera de servicio'
        : 'Disponible';
  const reservationLabel = reservation
    ? `${reservation.name}, ${reservation.time}`
    : '';
  const angle = (floorRotation ?? 0) * Math.PI / 180;
  const labelWidth = Math.max(64, Math.min(tableWidth(capacity),
    Math.abs(Math.cos(angle)) * tableWidth(capacity) + Math.abs(Math.sin(angle)) * 92) - 20);
  const labelHeight = Math.max(64, Math.abs(Math.sin(angle)) * tableWidth(capacity) + Math.abs(Math.cos(angle)) * 92 - 24);

  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || !onPress}
      accessibilityRole={occupied ? 'button' : 'checkbox'}
      accessibilityState={{ checked: selected, disabled: disabled || !onPress }}
      accessibilityLabel={`Mesa ${id}, ${capacity} plazas, ${statusLabel.toLowerCase()}${reservationLabel ? `, ${reservationLabel}` : detail ? `, ${detail}` : ''}`}
      style={({ pressed }) => [
        styles.tile,
        {
          width: compact ? compactWidthForCapacity(capacity) : tableWidth(capacity),
          height: compact ? 78 : 92,
          padding: compact ? spacing.sm : spacing.sm + 2,
        },
        selected && styles.tileSelected,
        occupied && styles.tileOccupied,
        unavailable && styles.tileUnavailable,
        disabled && styles.tileDisabled,
        pressed && !disabled && styles.tilePressed,
        floorRotation !== undefined && { backgroundColor: 'transparent', borderWidth: 0, overflow: 'visible' },
      ]}
    >
      {floorRotation !== undefined ? <View pointerEvents="none" style={[StyleSheet.absoluteFill,
        { borderRadius: radius.md, borderWidth: 1.5,
          backgroundColor: selected ? colors.charcoal : occupied ? colors.dangerBg : unavailable ? colors.surfaceSubtle : colors.surface,
          borderColor: selected ? colors.charcoal : occupied ? colors.dangerBorder : colors.line,
          transform: [{ rotate: `${floorRotation}deg` }] }]} /> : null}
      <View style={{ flex: 1, justifyContent: 'space-between', gap: spacing.xs, alignSelf: 'center',
        ...(floorRotation === undefined ? { width: '100%' } : { position: 'absolute',
          left: (tableWidth(capacity) - labelWidth) / 2, top: (92 - labelHeight) / 2,
          width: labelWidth, minHeight: labelHeight, flex: 0 }) }}>
      <View style={styles.titleRow}>
        <Text style={[styles.name, selected && styles.textSelected]}>{namePrefix}{id}</Text>
        <Text style={[styles.capacity, selected && styles.textSelected]}>{capacity} plazas</Text>
      </View>

      {reservation ? (
        <>
          <View style={styles.statusRow}>
            <View style={[styles.statusDot, styles.statusDotOccupied]} />
            <Text style={[styles.reservationName, selected && styles.textSelected]}>
              {reservation.name}
            </Text>
          </View>
          <Text style={[styles.reservationMeta, selected && styles.textSelected]}>
            {compactTimeInterval(reservation.time)}
          </Text>
        </>
      ) : (
        <View style={styles.statusRow}>
          <View
            style={[
              styles.statusDot,
              selected
                ? styles.statusDotSelected
                : occupied
                  ? styles.statusDotOccupied
                  : unavailable
                    ? styles.statusDotUnavailable
                    : styles.statusDotFree,
            ]}
          />
          <Text
            style={[
              styles.statusText,
              selected
                ? styles.textSelected
                : occupied
                  ? styles.statusOccupiedText
                  : unavailable
                    ? styles.statusUnavailableText
                    : styles.statusFreeText,
            ]}
          >
            {detail || statusLabel}
          </Text>
        </View>
      )}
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
  tileUnavailable: {
    backgroundColor: colors.surfaceSubtle,
    borderColor: colors.line,
  },
  tileDisabled: {
    opacity: 0.58,
  },
  tilePressed: {
    transform: [{ scale: 0.985 }],
    backgroundColor: colors.surfaceHighlight,
  },
  titleRow: { minWidth: 0, flexDirection: 'row', flexWrap: 'wrap', alignItems: 'baseline', justifyContent: 'space-between', gap: spacing.xs },
  name: {
    flexShrink: 0,
    maxWidth: '100%',
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '800',
    color: colors.ink,
  },
  capacity: {
    flexShrink: 0,
    fontFamily: typography.fontFamily,
    fontSize: 10,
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
  statusDotUnavailable: {
    backgroundColor: colors.neutral,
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
  statusUnavailableText: {
    color: colors.neutral,
  },
  reservationName: {
    flex: 1,
    fontFamily: typography.fontFamily,
    fontSize: 11.5,
    fontWeight: '800',
    color: colors.ink,
  },
  reservationMeta: {
    fontFamily: typography.fontFamily,
    fontSize: 9,
    fontWeight: '600',
    color: colors.inkSecondary,
    fontVariant: ['tabular-nums'],
  },
  textSelected: {
    color: colors.white,
  },
});
