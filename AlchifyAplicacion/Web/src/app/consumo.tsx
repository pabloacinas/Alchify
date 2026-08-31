import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, ScreenState } from '@/components/ui';
import { api } from '@/lib/api';
import { billingCadence, formatBillingDate, formatCurrency, formatQuantity } from '@/lib/billing-format';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { BillingConsumption, BillingMeter } from '@/types/api';

const meterIcons: Record<string, keyof typeof MaterialCommunityIcons.glyphMap> = {
  voice_minutes: 'phone-in-talk-outline',
  sms_messages: 'message-text-outline',
  whatsapp_messages: 'whatsapp',
};

const meterShortLabels: Record<string, string> = {
  voice_minutes: 'Voz',
  sms_messages: 'SMS',
  whatsapp_messages: 'WhatsApp',
};

export default function ConsumptionScreen() {
  const [consumption, setConsumption] = useState<BillingConsumption | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setConsumption(await api.billingConsumption());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo cargar el consumo del ciclo.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api.billingConsumption()
      .then((data) => { if (active) setConsumption(data); })
      .catch((reason) => {
        if (active) setError(reason instanceof Error ? reason.message : 'No se pudo cargar el consumo del ciclo.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  if (loading) {
    return (
      <AppShell title="Consumo" subtitle="Uso y coste estimado del ciclo actual" backAction={() => router.back()}>
        <ScreenState loading title="Calculando el consumo" message="Sumamos el uso de todos los restaurantes incluidos." />
      </AppShell>
    );
  }

  if (!consumption || error) {
    return (
      <AppShell title="Consumo" subtitle="Uso y coste estimado del ciclo actual" backAction={() => router.back()}>
        <ScreenState
          icon="chart-donut"
          title="No pudimos calcular tu consumo"
          message={error || 'Este restaurante todavía no tiene consumo configurado.'}
          actionLabel="Volver a intentar"
          onAction={load}
        />
      </AppShell>
    );
  }

  return (
    <AppShell title="Consumo" subtitle="Uso y coste estimado del ciclo actual" backAction={() => router.back()}>
      <View style={styles.page}>
        <View style={styles.estimate}>
          <View style={styles.estimateHeader}>
            <View style={styles.estimateCopy}>
              <Text style={styles.estimateTitle}>Estimación actual</Text>
              <Text style={styles.estimateSubtitle}>Importe si el ciclo cerrase hoy</Text>
            </View>
            <View style={styles.estimateTotalBlock}>
              <Text style={styles.estimateTotal}>{formatCurrency(consumption.current_total, consumption.currency)}</Text>
              <Text style={styles.taxNote}>Impuestos no incluidos</Text>
            </View>
          </View>
          <View style={styles.ledger}>
            <LedgerLine label={`Cuota fija · ${billingCadence(consumption.billing_interval_months).toLowerCase()}`} amount={consumption.fixed_amount} currency={consumption.currency} />
            <LedgerLine label="Consumo variable por exceso" amount={consumption.variable_amount} currency={consumption.currency} />
          </View>
          <View style={styles.estimateFooter}>
            <MaterialCommunityIcons name="calendar-range" size={18} color={colors.primary} />
            <Text style={styles.estimateFooterText}>
              Del {formatBillingDate(consumption.cycle_start)} al {formatBillingDate(consumption.cycle_end)}
            </Text>
            <View style={styles.nextChargePill}>
              <Text style={styles.nextChargeText}>Próximo cobro · {formatBillingDate(consumption.next_charge_on)}</Text>
            </View>
          </View>
        </View>

        <CalloutBanner
          title="Estimación, no factura"
          message="El importe cambia con el uso registrado. Esta vista es informativa y no limita los servicios al alcanzar un tope."
          icon="receipt-text-outline"
        />

        <View style={styles.section}>
          <View style={styles.sectionHeading}>
            <View>
              <Text style={styles.sectionTitle}>Uso del ciclo</Text>
              <Text style={styles.sectionSubtitle}>
                {consumption.shared_pool ? 'Consumo acumulado de todo el pool' : 'Consumo acumulado del restaurante'}
              </Text>
            </View>
            {consumption.shared_pool ? (
              <View style={styles.poolBadge}>
                <MaterialCommunityIcons name="account-group-outline" size={16} color={colors.primary} />
                <Text style={styles.poolBadgeText}>Pool compartido</Text>
              </View>
            ) : null}
          </View>
          <View>
            {consumption.meters.map((meter, index) => (
              <MeterRow
                key={meter.code}
                meter={meter}
                currency={consumption.currency}
                divider={index < consumption.meters.length - 1}
              />
            ))}
          </View>
        </View>

        {consumption.shared_pool ? (
          <View style={styles.section}>
            <View style={styles.sectionHeading}>
              <View>
                <Text style={styles.sectionTitle}>Detalle por restaurante</Text>
                <Text style={styles.sectionSubtitle}>La suma de estas sedes forma el consumo anterior.</Text>
              </View>
            </View>
            <View style={styles.memberUsageList}>
              {consumption.members.map((member) => (
                <View key={member.restaurant_id} style={styles.memberUsageRow}>
                  <View style={styles.memberIdentity}>
                    <View style={styles.memberIcon}>
                      <MaterialCommunityIcons name="silverware-fork-knife" size={17} color={colors.primary} />
                    </View>
                    <View style={styles.memberCopy}>
                      <Text style={styles.memberName}>{member.name}</Text>
                      <Text style={styles.memberId}>{member.restaurant_id}</Text>
                    </View>
                  </View>
                  <View style={styles.memberMetrics}>
                    {consumption.meters.map((meter) => (
                      <View key={meter.code} style={styles.memberMetric}>
                        <Text style={styles.memberMetricLabel}>{meterShortLabels[meter.code] || meter.name}</Text>
                        <Text style={styles.memberMetricValue}>
                          {formatQuantity(member.usage[meter.code] || 0)}
                        </Text>
                      </View>
                    ))}
                  </View>
                </View>
              ))}
            </View>
          </View>
        ) : null}
      </View>
    </AppShell>
  );
}

function LedgerLine({ label, amount, currency }: { label: string; amount: number; currency: string }) {
  return (
    <View style={styles.ledgerLine}>
      <Text style={styles.ledgerLabel}>{label}</Text>
      <Text style={styles.ledgerAmount}>{formatCurrency(amount, currency)}</Text>
    </View>
  );
}

function MeterRow({ meter, currency, divider }: { meter: BillingMeter; currency: string; divider: boolean }) {
  const exceeded = meter.overage > 0;
  return (
    <View style={[styles.meterRow, divider && styles.meterDivider]}>
      <View style={styles.meterTop}>
        <View style={styles.meterIdentity}>
          <View style={styles.meterIcon}>
            <MaterialCommunityIcons name={meterIcons[meter.code] || 'chart-box-outline'} size={21} color={colors.ink} />
          </View>
          <View style={styles.meterCopy}>
            <Text style={styles.meterName}>{meter.name}</Text>
            <Text style={styles.meterMeasure}>
              {formatQuantity(meter.used)} de {formatQuantity(meter.included)} {meter.unit_label}
            </Text>
          </View>
        </View>
        <View style={styles.meterStatus}>
          <Text style={[styles.meterStatusValue, exceeded && styles.meterStatusExceeded]}>
            {exceeded ? `+${formatQuantity(meter.overage)} de exceso` : `${formatQuantity(meter.remaining)} disponibles`}
          </Text>
          <Text style={styles.meterCost}>
            {exceeded
              ? `${formatCurrency(meter.overage_amount, currency)} variable`
              : `Exceso a ${formatCurrency(meter.overage_unit_price, currency)} / ud.`}
          </Text>
        </View>
      </View>
      <View
        style={styles.progressTrack}
        accessibilityRole="progressbar"
        accessibilityLabel={`Consumo de ${meter.name}`}
        accessibilityValue={{ min: 0, max: 100, now: Math.round(meter.percentage) }}
      >
        <View
          style={[
            styles.progressFill,
            exceeded && styles.progressExceeded,
            { width: `${Math.max(2, meter.percentage)}%` as `${number}%` },
          ]}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { maxWidth: 920, gap: spacing.xl },
  estimate: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.lg,
    overflow: 'hidden',
  },
  estimateHeader: {
    padding: spacing.xxl,
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    gap: spacing.lg,
  },
  estimateCopy: { gap: spacing.xs },
  estimateTitle: { ...typography.sectionTitle, fontSize: 20, lineHeight: 26, color: colors.ink },
  estimateSubtitle: { ...typography.caption, color: colors.muted },
  estimateTotalBlock: { alignItems: 'flex-end' },
  estimateTotal: { fontFamily: typography.fontFamily, fontSize: 30, lineHeight: 36, fontWeight: '800', color: colors.ink },
  taxNote: { ...typography.caption, color: colors.muted },
  ledger: { borderTopWidth: 1, borderBottomWidth: 1, borderColor: colors.line, paddingHorizontal: spacing.xxl, paddingVertical: spacing.md, gap: spacing.sm },
  ledgerLine: { flexDirection: 'row', justifyContent: 'space-between', gap: spacing.lg },
  ledgerLabel: { ...typography.body, color: colors.inkSecondary, flex: 1 },
  ledgerAmount: { ...typography.bodyMedium, color: colors.ink, fontVariant: ['tabular-nums'] },
  estimateFooter: { paddingHorizontal: spacing.xxl, paddingVertical: spacing.lg, flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.sm },
  estimateFooterText: { ...typography.captionMedium, color: colors.inkSecondary, flex: 1, minWidth: 220 },
  nextChargePill: { backgroundColor: colors.primarySubtle, borderRadius: radius.pill, paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  nextChargeText: { ...typography.badge, color: colors.primary },
  section: { borderTopWidth: 2, borderTopColor: colors.ink, paddingTop: spacing.lg },
  sectionHeading: { flexDirection: 'row', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.md, marginBottom: spacing.md },
  sectionTitle: { ...typography.sectionTitle, color: colors.ink },
  sectionSubtitle: { ...typography.caption, color: colors.inkSecondary, marginTop: spacing.xs },
  poolBadge: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs, borderWidth: 1, borderColor: colors.primaryBorder, backgroundColor: colors.primarySubtle, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, borderRadius: radius.pill },
  poolBadgeText: { ...typography.label, color: colors.primary },
  meterRow: { paddingVertical: spacing.lg, gap: spacing.md },
  meterDivider: { borderBottomWidth: 1, borderBottomColor: colors.line },
  meterTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: spacing.lg },
  meterIdentity: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, flex: 1, minWidth: 240 },
  meterIcon: { width: 44, height: 44, borderRadius: radius.md, backgroundColor: colors.surfaceSubtle, alignItems: 'center', justifyContent: 'center' },
  meterCopy: { flex: 1, gap: 2 },
  meterName: { ...typography.itemTitle, color: colors.ink },
  meterMeasure: { ...typography.caption, color: colors.inkSecondary },
  meterStatus: { alignItems: 'flex-end', minWidth: 180, gap: 2 },
  meterStatusValue: { ...typography.label, color: colors.success },
  meterStatusExceeded: { color: colors.warning },
  meterCost: { ...typography.caption, color: colors.inkSecondary },
  progressTrack: { height: 8, borderRadius: radius.pill, backgroundColor: colors.surfaceSubtle, overflow: 'hidden' },
  progressFill: { height: '100%', borderRadius: radius.pill, backgroundColor: colors.success },
  progressExceeded: { backgroundColor: colors.warning },
  memberUsageList: { borderTopWidth: 1, borderTopColor: colors.line },
  memberUsageRow: { minHeight: 88, paddingVertical: spacing.md, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.lg, borderBottomWidth: 1, borderBottomColor: colors.line },
  memberIdentity: { minWidth: 220, flex: 1, flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  memberIcon: { width: 36, height: 36, borderRadius: radius.pill, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center' },
  memberCopy: { flex: 1, gap: 2 },
  memberName: { ...typography.itemTitle, color: colors.ink },
  memberId: { ...typography.caption, color: colors.inkSecondary },
  memberMetrics: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'flex-end', gap: spacing.xl },
  memberMetric: { minWidth: 72, alignItems: 'flex-end', gap: 2 },
  memberMetricLabel: { ...typography.badge, color: colors.inkSecondary },
  memberMetricValue: { ...typography.itemTitle, color: colors.ink, fontVariant: ['tabular-nums'] },
});
