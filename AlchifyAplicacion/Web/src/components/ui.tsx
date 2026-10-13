import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import React from 'react';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
  type StyleProp,
  type TextInputProps,
  type TextStyle,
  type ViewStyle,
} from 'react-native';

import { colors, radius, shadows, spacing, touchTarget, typography } from '@/theme/tokens';
import type { ReservationStatus } from '@/types/api';

// ==========================================
// 1. BUTTONS
// ==========================================

export type ButtonTone = 'primary' | 'secondary' | 'quiet' | 'danger' | 'ghost';
export type ButtonSize = 'sm' | 'md' | 'lg';

export function PrimaryButton({
  label,
  onPress,
  disabled,
  loading,
  tone = 'primary',
  size = 'md',
  icon,
  style,
}: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  loading?: boolean;
  tone?: ButtonTone;
  size?: ButtonSize;
  icon?: keyof typeof MaterialCommunityIcons.glyphMap;
  style?: StyleProp<ViewStyle>;
}) {
  const isDisabled = disabled || loading;

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: Boolean(isDisabled) }}
      disabled={isDisabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.buttonBase,
        size === 'sm' && styles.buttonSm,
        size === 'md' && styles.buttonMd,
        size === 'lg' && styles.buttonLg,
        tone === 'primary' && styles.buttonPrimary,
        tone === 'secondary' && styles.buttonSecondary,
        tone === 'quiet' && styles.buttonQuiet,
        tone === 'danger' && styles.buttonDanger,
        tone === 'ghost' && styles.buttonGhost,
        pressed && !isDisabled && styles.buttonPressed,
        isDisabled && styles.buttonDisabled,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator
          size="small"
          color={tone === 'primary' || tone === 'danger' ? colors.white : colors.ink}
        />
      ) : (
        <View style={styles.buttonInner}>
          {icon ? (
            <MaterialCommunityIcons
              name={icon}
              size={size === 'sm' ? 18 : 20}
              color={
                tone === 'primary' || tone === 'danger'
                  ? colors.white
                  : tone === 'ghost'
                  ? colors.primary
                  : colors.ink
              }
              style={{ marginRight: spacing.xs }}
            />
          ) : null}
          <Text
            style={[
              styles.buttonText,
              size === 'sm' && styles.buttonTextSm,
              size === 'lg' && styles.buttonTextLg,
              (tone === 'primary' || tone === 'danger') && styles.buttonTextWhite,
              (tone === 'secondary' || tone === 'quiet') && styles.buttonTextDark,
              tone === 'ghost' && styles.buttonTextGhost,
            ]}
          >
            {label}
          </Text>
        </View>
      )}
    </Pressable>
  );
}

export function IconButton({
  icon,
  label,
  onPress,
  size = 44,
  iconSize = 22,
  tone = 'default',
  disabled,
  style,
}: {
  icon: keyof typeof MaterialCommunityIcons.glyphMap;
  label: string;
  onPress: () => void;
  size?: number;
  iconSize?: number;
  tone?: 'default' | 'primary' | 'subtle';
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: Boolean(disabled) }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.iconButtonBase,
        { width: size, height: size, borderRadius: radius.md },
        tone === 'default' && styles.iconButtonDefault,
        tone === 'primary' && styles.iconButtonPrimary,
        tone === 'subtle' && styles.iconButtonSubtle,
        pressed && !disabled && styles.buttonPressed,
        disabled && styles.buttonDisabled,
        style,
      ]}
    >
      <MaterialCommunityIcons
        name={icon}
        size={iconSize}
        color={
          tone === 'primary'
            ? colors.white
            : tone === 'subtle'
            ? colors.muted
            : colors.ink
        }
      />
    </Pressable>
  );
}

// ==========================================
// 2. FORM FIELDS & INPUTS
// ==========================================

export function Field({
  label,
  error,
  helperText,
  icon,
  onClear,
  style,
  inputStyle,
  ...props
}: TextInputProps & {
  label: string;
  error?: string;
  helperText?: string;
  icon?: keyof typeof MaterialCommunityIcons.glyphMap;
  onClear?: () => void;
  style?: StyleProp<ViewStyle>;
  inputStyle?: StyleProp<TextStyle>;
}) {
  const [focused, setFocused] = React.useState(false);

  return (
    <View style={[styles.fieldWrap, style]}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <View
        style={[
          styles.inputContainer,
          focused && styles.inputFocused,
          error ? styles.inputError : null,
          props.editable === false ? styles.inputDisabled : null,
        ]}
      >
        {icon ? (
          <MaterialCommunityIcons
            name={icon}
            size={20}
            color={focused ? colors.primary : colors.muted}
            style={styles.inputLeftIcon}
          />
        ) : null}
        <TextInput
          accessibilityLabel={label}
          placeholderTextColor={colors.mutedLight}
          onFocus={(e) => {
            setFocused(true);
            props.onFocus?.(e);
          }}
          onBlur={(e) => {
            setFocused(false);
            props.onBlur?.(e);
          }}
          style={[styles.input, inputStyle]}
          {...props}
        />
        {onClear && props.value ? (
          <Pressable
            onPress={onClear}
            accessibilityRole="button"
            accessibilityLabel="Borrar contenido"
            style={styles.inputClearBtn}
          >
            <MaterialCommunityIcons name="close-circle" size={18} color={colors.muted} />
          </Pressable>
        ) : null}
      </View>
      {error ? (
        <View style={styles.errorRow}>
          <MaterialCommunityIcons name="alert-circle-outline" size={15} color={colors.danger} />
          <Text style={styles.errorText}>{error}</Text>
        </View>
      ) : helperText ? (
        <Text style={styles.helperText}>{helperText}</Text>
      ) : null}
    </View>
  );
}

// ==========================================
// 3. STEPPER (PAX)
// ==========================================

export function NumberStepper({
  value,
  onChange,
    min = 1,
    max = 50,
    label = 'Comensales',
    valueSingular = 'persona',
    valuePlural = 'personas',
    disabled,
}: {
  value: number;
  onChange: (value: number) => void;
    min?: number;
    max?: number;
    label?: string;
    valueSingular?: string;
    valuePlural?: string;
    disabled?: boolean;
}) {
  return (
    <View style={styles.stepperContainer}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <View style={styles.stepperRow}>
        <Pressable
          onPress={() => onChange(Math.max(min, value - 1))}
          disabled={disabled || value <= min}
          accessibilityRole="button"
          accessibilityLabel={`Reducir ${label.toLowerCase()}`}
          style={({ pressed }) => [
            styles.stepperBtn,
            (disabled || value <= min) && styles.stepperBtnDisabled,
            pressed && styles.buttonPressed,
          ]}
        >
          <MaterialCommunityIcons
            name="minus"
            size={22}
            color={value <= min ? colors.mutedLight : colors.ink}
          />
        </Pressable>

          <View style={styles.stepperValueBox}>
            <Text style={styles.stepperValueText}>{value}</Text>
            <Text style={styles.stepperSubtext}>{value === 1 ? valueSingular : valuePlural}</Text>
        </View>

        <Pressable
          onPress={() => onChange(Math.min(max, value + 1))}
          disabled={disabled || value >= max}
          accessibilityRole="button"
          accessibilityLabel={`Aumentar ${label.toLowerCase()}`}
          style={({ pressed }) => [
            styles.stepperBtn,
            (disabled || value >= max) && styles.stepperBtnDisabled,
            pressed && styles.buttonPressed,
          ]}
        >
          <MaterialCommunityIcons
            name="plus"
            size={22}
            color={value >= max ? colors.mutedLight : colors.ink}
          />
        </Pressable>
      </View>
    </View>
  );
}

// ==========================================
// 4. SEGMENTED CONTROL
// ==========================================

export function SegmentedControl<T extends string>({
  options,
  selected,
  onSelect,
  disabled,
  size = 'md',
}: {
  options: { value: T; label: string; icon?: keyof typeof MaterialCommunityIcons.glyphMap }[];
  selected: T;
  onSelect: (value: T) => void;
  disabled?: boolean;
  size?: 'sm' | 'md';
}) {
  return (
    <View style={[styles.segmentedContainer, size === 'sm' && styles.segmentedContainerSm]}>
      {options.map((opt) => {
        const isSelected = opt.value === selected;
        return (
          <Pressable
            key={opt.value}
            disabled={disabled}
            onPress={() => onSelect(opt.value)}
            accessibilityRole="tab"
            accessibilityState={{ selected: isSelected, disabled: Boolean(disabled) }}
            style={({ pressed }) => [
              styles.segmentedTab,
              size === 'sm' && styles.segmentedTabSm,
              isSelected && styles.segmentedTabActive,
              pressed && !disabled && !isSelected && styles.segmentedTabPressed,
              disabled && styles.buttonDisabled,
            ]}
          >
            {opt.icon ? (
              <MaterialCommunityIcons
                name={opt.icon}
                size={size === 'sm' ? 16 : 18}
                color={isSelected ? colors.white : colors.ink}
                style={{ marginRight: 6 }}
              />
            ) : null}
            <Text
              style={[
                styles.segmentedText,
                size === 'sm' && styles.segmentedTextSm,
                isSelected && styles.segmentedTextActive,
              ]}
            >
              {opt.label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

// ==========================================
// 5. STATUS BADGE
// ==========================================

export function StatusBadge({ status }: { status: ReservationStatus }) {
  const config = {
    pendiente: {
      label: 'Pendiente',
      icon: 'clock-alert-outline' as const,
      color: colors.warning,
      bg: colors.warningBg,
      border: colors.warningBorder,
    },
    confirmada: {
      label: 'Confirmada',
      icon: 'check-circle-outline' as const,
      color: colors.success,
      bg: colors.successBg,
      border: colors.successBorder,
    },
    finalizada: {
      label: 'Finalizada',
      icon: 'clock-check-outline' as const,
      color: colors.neutral,
      bg: colors.neutralBg,
      border: colors.neutralBorder,
    },
    cancelada: {
      label: 'Cancelada',
      icon: 'close-circle-outline' as const,
      color: colors.danger,
      bg: colors.dangerBg,
      border: colors.dangerBorder,
    },
  }[status] || {
    label: status,
    icon: 'information-outline' as const,
    color: colors.muted,
    bg: colors.surfaceSubtle,
    border: colors.line,
  };

  return (
    <View style={[styles.badgeBase, { backgroundColor: config.bg, borderColor: config.border }]}>
      <MaterialCommunityIcons name={config.icon} size={13} color={config.color} style={{ marginRight: 4 }} />
      <Text style={[styles.badgeText, { color: config.color }]}>{config.label}</Text>
    </View>
  );
}

// ==========================================
// 6. SCREEN & EMPTY STATES
// ==========================================

export function ScreenState({
  title,
  message,
  actionLabel,
  onAction,
  loading,
  icon = 'calendar-blank-outline',
}: {
  title: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
  loading?: boolean;
  icon?: keyof typeof MaterialCommunityIcons.glyphMap;
}) {
  return (
    <View style={styles.stateWrap} accessibilityRole={loading ? 'progressbar' : undefined}>
      {loading ? (
        <View style={styles.stateIconCircle}>
          <ActivityIndicator color={colors.primary} size="large" />
        </View>
      ) : (
        <View style={styles.stateIconCircle}>
          <MaterialCommunityIcons name={icon} size={32} color={colors.primary} />
        </View>
      )}
      <Text style={styles.stateTitle}>{title}</Text>
      <Text style={styles.stateMessage}>{message}</Text>
      {actionLabel && onAction && !loading ? (
        <PrimaryButton
          label={actionLabel}
          onPress={onAction}
          tone="quiet"
          size="sm"
          style={{ marginTop: spacing.md }}
        />
      ) : null}
    </View>
  );
}

// ==========================================
// 7. CALLOUT / BANNER
// ==========================================

export function CalloutBanner({
  title,
  message,
  tone = 'info',
  icon,
}: {
  title: string;
  message?: string;
  tone?: 'info' | 'warning' | 'danger' | 'success';
  icon?: keyof typeof MaterialCommunityIcons.glyphMap;
}) {
  const toneMap = {
    info: {
      bg: colors.surfaceSubtle,
      border: colors.line,
      icon: (icon || 'information-outline') as keyof typeof MaterialCommunityIcons.glyphMap,
      iconColor: colors.inkSecondary,
    },
    warning: {
      bg: colors.warningBg,
      border: colors.warningBorder,
      icon: (icon || 'alert-outline') as keyof typeof MaterialCommunityIcons.glyphMap,
      iconColor: colors.warning,
    },
    danger: {
      bg: colors.dangerBg,
      border: colors.dangerBorder,
      icon: (icon || 'alert-circle-outline') as keyof typeof MaterialCommunityIcons.glyphMap,
      iconColor: colors.danger,
    },
    success: {
      bg: colors.successBg,
      border: colors.successBorder,
      icon: (icon || 'check-circle-outline') as keyof typeof MaterialCommunityIcons.glyphMap,
      iconColor: colors.success,
    },
  }[tone];

  return (
    <View style={[styles.calloutBase, { backgroundColor: toneMap.bg, borderColor: toneMap.border }]}>
      <MaterialCommunityIcons name={toneMap.icon} size={20} color={toneMap.iconColor} style={styles.calloutIcon} />
      <View style={styles.calloutContent}>
        <Text style={styles.calloutTitle}>{title}</Text>
        {message ? <Text style={styles.calloutMessage}>{message}</Text> : null}
      </View>
    </View>
  );
}

// ==========================================
// 8. SECTION CARD
// ==========================================

export function SectionCard({
  title,
  subtitle,
  children,
  action,
  style,
}: {
  title?: string;
  subtitle?: string;
  children: React.ReactNode;
  action?: React.ReactNode;
  style?: StyleProp<ViewStyle>;
}) {
  return (
    <View style={[styles.cardBase, style]}>
      {title ? (
        <View style={styles.cardHeader}>
          <View style={{ flex: 1 }}>
            <Text style={styles.cardTitle}>{title}</Text>
            {subtitle ? <Text style={styles.cardSubtitle}>{subtitle}</Text> : null}
          </View>
          {action ? <View>{action}</View> : null}
        </View>
      ) : null}
      <View style={styles.cardBody}>{children}</View>
    </View>
  );
}

// ==========================================
// STYLES
// ==========================================

const styles = StyleSheet.create({
  // Buttons
  buttonBase: {
    minHeight: touchTarget,
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: spacing.lg,
    flexDirection: 'row',
  },
  buttonSm: {
    minHeight: 44,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
  },
  buttonMd: {
    minHeight: 48,
    paddingHorizontal: spacing.lg,
  },
  buttonLg: {
    minHeight: 54,
    paddingHorizontal: spacing.xl,
  },
  buttonPrimary: {
    backgroundColor: colors.primary,
    ...shadows.sm,
  },
  buttonSecondary: {
    backgroundColor: colors.surfaceSubtle,
    borderWidth: 1,
    borderColor: colors.line,
  },
  buttonQuiet: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
  },
  buttonDanger: {
    backgroundColor: colors.danger,
    ...shadows.sm,
  },
  buttonGhost: {
    backgroundColor: 'transparent',
  },
  buttonPressed: {
    opacity: 0.82,
    transform: [{ scale: 0.985 }],
  },
  buttonDisabled: {
    opacity: 0.45,
  },
  buttonInner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonText: {
    fontFamily: typography.fontFamily,
    fontSize: 15,
    fontWeight: '700',
    letterSpacing: -0.2,
  },
  buttonTextSm: {
    fontSize: 13,
  },
  buttonTextLg: {
    fontSize: 16,
  },
  buttonTextWhite: {
    color: colors.white,
  },
  buttonTextDark: {
    color: colors.ink,
  },
  buttonTextGhost: {
    color: colors.primary,
  },

  // Icon Button
  iconButtonBase: {
    alignItems: 'center',
    justifyContent: 'center',
  },
  iconButtonDefault: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
  },
  iconButtonPrimary: {
    backgroundColor: colors.primary,
  },
  iconButtonSubtle: {
    backgroundColor: colors.surfaceSubtle,
  },

  // Fields
  fieldWrap: {
    gap: spacing.xs,
  },
  fieldLabel: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    fontWeight: '600',
    color: colors.inkSecondary,
    marginBottom: 2,
  },
  inputContainer: {
    minHeight: touchTarget,
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.line,
    borderRadius: radius.md,
    paddingHorizontal: spacing.md,
  },
  inputFocused: {
    borderColor: colors.primary,
    backgroundColor: colors.surface,
  },
  inputError: {
    borderColor: colors.danger,
    backgroundColor: '#FFF8F8',
  },
  inputDisabled: {
    backgroundColor: colors.surfaceSubtle,
    borderColor: colors.lineSubtle,
    opacity: 0.8,
  },
  inputLeftIcon: {
    marginRight: spacing.sm,
  },
  input: {
    flex: 1,
    fontFamily: typography.fontFamily,
    fontSize: 15,
    color: colors.ink,
    minHeight: touchTarget,
    paddingVertical: spacing.sm,
    outlineStyle: 'none',
  } as any,
  inputClearBtn: {
    padding: spacing.xs,
    marginLeft: spacing.xs,
  },
  errorRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.xs,
    marginTop: 2,
  },
  errorText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.danger,
    fontWeight: '500',
  },
  helperText: {
    fontFamily: typography.fontFamily,
    fontSize: 12,
    color: colors.muted,
  },

  // Stepper
  stepperContainer: {
    gap: spacing.xs,
  },
  stepperRow: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.line,
    borderRadius: radius.md,
    padding: spacing.xs,
  },
  stepperBtn: {
    width: 44,
    height: 44,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSubtle,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepperBtnDisabled: {
    opacity: 0.35,
  },
  stepperValueBox: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepperValueText: {
    fontFamily: typography.fontFamily,
    fontSize: 20,
    fontWeight: '800',
    color: colors.ink,
    fontVariant: ['tabular-nums'],
  },
  stepperSubtext: {
    fontFamily: typography.fontFamily,
    fontSize: 11,
    color: colors.muted,
    fontWeight: '500',
  },

  // Segmented Control
  segmentedContainer: {
    flexDirection: 'row',
    backgroundColor: colors.surfaceSubtle,
    borderRadius: radius.md,
    padding: 3,
    borderWidth: 1,
    borderColor: colors.line,
  },
  segmentedContainerSm: {
    borderRadius: radius.sm,
    padding: 2,
  },
  segmentedTab: {
    flex: 1,
    minHeight: 44,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.sm,
    paddingHorizontal: spacing.sm,
  },
  segmentedTabSm: {
    minHeight: 40,
    paddingHorizontal: spacing.xs,
  },
  segmentedTabActive: {
    backgroundColor: colors.charcoal,
    ...shadows.sm,
  },
  segmentedTabPressed: {
    backgroundColor: colors.surfaceHighlight,
  },
  segmentedText: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '600',
    color: colors.inkSecondary,
  },
  segmentedTextSm: {
    fontSize: 12,
  },
  segmentedTextActive: {
    color: colors.white,
    fontWeight: '700',
  },

  // Status Badge
  badgeBase: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: spacing.sm,
    paddingVertical: 3,
    borderRadius: radius.pill,
    borderWidth: 1,
    alignSelf: 'flex-start',
  },
  badgeText: {
    fontFamily: typography.fontFamily,
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 0.1,
  },

  // Screen State
  stateWrap: {
    flex: 1,
    minHeight: 260,
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.xl,
    gap: spacing.sm,
  },
  stateIconCircle: {
    width: 64,
    height: 64,
    borderRadius: 32,
    backgroundColor: colors.primarySubtle,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.xs,
  },
  stateTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 18,
    fontWeight: '800',
    color: colors.ink,
    textAlign: 'center',
  },
  stateMessage: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    lineHeight: 20,
    color: colors.muted,
    textAlign: 'center',
    maxWidth: 380,
  },

  // Callout Banner
  calloutBase: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    padding: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1,
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  calloutIcon: {
    marginTop: 1,
  },
  calloutContent: {
    flex: 1,
    gap: 2,
  },
  calloutTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '700',
    color: colors.ink,
  },
  calloutMessage: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    lineHeight: 18,
    color: colors.inkSecondary,
  },

  // Section Card
  cardBase: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.line,
    overflow: 'hidden',
    marginBottom: spacing.md,
  },
  cardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.lg,
    paddingBottom: spacing.sm,
  },
  cardTitle: {
    fontFamily: typography.fontFamily,
    fontSize: 16,
    fontWeight: '800',
    color: colors.ink,
  },
  cardSubtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 13,
    color: colors.muted,
    marginTop: 2,
  },
  cardBody: {
    padding: spacing.lg,
    gap: spacing.md,
  },
});

export function FieldLabel({ label }: { label: string }) {
  return <Text style={styles.fieldLabel}>{label}</Text>;
}
