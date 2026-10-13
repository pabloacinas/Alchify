import { StyleSheet, Text, TextInput, View } from 'react-native';
import { PrimaryButton } from '@/components/ui';
import { colors, radius, spacing, typography } from '@/theme/tokens';

export function FloorBackgroundControls({ width, height, disabled, onWidth, onHeight, onScale, onReset, onMove, onCenter }: {
  width: string; height: string; disabled: boolean;
  onWidth: (value: string) => void; onHeight: (value: string) => void;
  onScale: (factor: number) => void; onReset: () => void;
  onMove: (x: number, y: number) => void; onCenter: () => void;
}) {
  return <View style={styles.container}>
    <Text style={styles.label}>Tamaño de la imagen de fondo</Text>
    <View style={styles.row}>
      <Text style={styles.label}>Ancho</Text>
      <TextInput accessibilityLabel="Ancho de la imagen de fondo" value={width} onChangeText={onWidth}
        editable={!disabled} keyboardType="decimal-pad" style={styles.input} />
      <Text style={styles.label}>Alto</Text>
      <TextInput accessibilityLabel="Alto de la imagen de fondo" value={height} onChangeText={onHeight}
        editable={!disabled} keyboardType="decimal-pad" style={styles.input} />
      <PrimaryButton label="Reducir fondo" icon="minus" tone="secondary" size="md" disabled={disabled} onPress={() => onScale(0.9)} />
      <PrimaryButton label="Aumentar fondo" icon="plus" tone="secondary" size="md" disabled={disabled} onPress={() => onScale(1.1)} />
      <PrimaryButton label="Ajustar fondo al plano" tone="quiet" size="md" disabled={disabled} onPress={onReset} />
    </View>
    <View style={styles.row}>
      <Text style={styles.label}>Mover imagen</Text>
      <PrimaryButton label="Fondo ←" size="md" tone="secondary" disabled={disabled} onPress={() => onMove(-20, 0)} />
      <PrimaryButton label="Fondo ↑" size="md" tone="secondary" disabled={disabled} onPress={() => onMove(0, -20)} />
      <PrimaryButton label="Fondo ↓" size="md" tone="secondary" disabled={disabled} onPress={() => onMove(0, 20)} />
      <PrimaryButton label="Fondo →" size="md" tone="secondary" disabled={disabled} onPress={() => onMove(20, 0)} />
      <PrimaryButton label="Centrar fondo" size="md" tone="quiet" disabled={disabled} onPress={onCenter} />
    </View>
  </View>;
}

const styles = StyleSheet.create({
  container: { gap: spacing.sm, padding: spacing.sm, borderWidth: 1, borderColor: colors.line, borderRadius: radius.md },
  row: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.sm },
  input: { width: 100, minHeight: 44, paddingHorizontal: 10, borderWidth: 1, borderColor: colors.line, borderRadius: radius.sm, color: colors.ink },
  label: { fontFamily: typography.fontFamily, fontSize: 13, color: colors.ink },
});
