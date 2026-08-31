import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { CalloutBanner, ScreenState } from '@/components/ui';
import { api } from '@/lib/api';
import { billingCadence, formatBillingDate, formatCurrency, formatQuantity } from '@/lib/billing-format';
import { colors, radius, spacing, typography } from '@/theme/tokens';
import type { BillingPlan, BillingPlanComponent } from '@/types/api';

const componentIcons: Record<string, keyof typeof MaterialCommunityIcons.glyphMap> = {
  voice: 'phone-in-talk-outline',
  sms: 'message-text-outline',
  whatsapp: 'whatsapp',
  'whatsapp-ai': 'robot-outline',
};

export default function MyPlanScreen() {
  const [plan, setPlan] = useState<BillingPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setPlan(await api.billingPlan());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo cargar la información del plan.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api.billingPlan()
      .then((data) => { if (active) setPlan(data); })
      .catch((reason) => {
        if (active) setError(reason instanceof Error ? reason.message : 'No se pudo cargar la información del plan.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  if (loading) {
    return (
      <AppShell title="Mi Plan" subtitle="Tu suscripción, de un vistazo" backAction={() => router.back()}>
        <ScreenState loading title="Consultando tu plan" message="Estamos recuperando la configuración actual." />
      </AppShell>
    );
  }

  if (!plan || error) {
    return (
      <AppShell title="Mi Plan" subtitle="Tu suscripción, de un vistazo" backAction={() => router.back()}>
        <ScreenState
          icon="wallet-membership"
          title="No pudimos mostrar tu plan"
          message={error || 'Este restaurante todavía no tiene un plan configurado.'}
          actionLabel="Volver a intentar"
          onAction={load}
        />
      </AppShell>
    );
  }

  const { subscription, plan: detail } = plan;

  return (
    <AppShell title="Mi Plan" subtitle="Tu suscripción, de un vistazo" backAction={() => router.back()}>
      <View style={styles.page}>
        <View style={styles.planHeader}>
          <View style={styles.planHeaderMain}>
            <View style={styles.statusRow}>
              <View style={styles.statusDot} />
              <Text style={styles.statusText}>Plan activo</Text>
            </View>
            <Text style={styles.planName}>{subscription.display_name}</Text>
            {detail.description ? <Text style={styles.planDescription}>{detail.description}</Text> : null}
          </View>
          <View style={styles.planPriceBlock}>
            <Text style={styles.planPrice}>{formatCurrency(detail.monthly_fixed_amount, detail.currency)}</Text>
            <Text style={styles.planPriceUnit}>al mes</Text>
          </View>
        </View>

        <View style={styles.billingStrip}>
          <BillingFact icon="calendar-start" label="Alta" value={formatBillingDate(subscription.starts_on)} />
          <BillingFact icon="calendar-sync" label="Periodicidad" value={billingCadence(subscription.billing_interval_months)} />
          <BillingFact icon="calendar-check-outline" label="Próximo ciclo" value={formatBillingDate(subscription.next_charge_on)} />
        </View>

        <CalloutBanner
          title="Información de referencia"
          message="El plan y sus extras muestran tu acuerdo actual, pero no activan ni bloquean funciones de la aplicación."
          icon="information-outline"
        />

        <View style={styles.section}>
          <View style={styles.sectionHeading}>
            <Text style={styles.sectionTitle}>Lo que incluye</Text>
            <Text style={styles.sectionSubtitle}>{detail.components.length} servicios y extras configurados</Text>
          </View>
          <View>
            {detail.components.map((component, index) => (
              <PlanComponentRow
                key={component.code}
                component={component}
                currency={detail.currency}
                divider={index < detail.components.length - 1}
              />
            ))}
          </View>
        </View>

        <View style={styles.section}>
          <View style={styles.sectionHeading}>
            <Text style={styles.sectionTitle}>{subscription.shared_pool ? 'Pool compartido' : 'Restaurante incluido'}</Text>
            <Text style={styles.sectionSubtitle}>
              {subscription.shared_pool
                ? 'Todos los restaurantes consumen de los mismos límites.'
                : 'El consumo de este plan pertenece a un único restaurante.'}
            </Text>
          </View>
          <View style={styles.memberList}>
            {subscription.members.map((member) => (
              <View key={member.restaurant_id} style={styles.memberRow}>
                <View style={styles.memberMark}>
                  <MaterialCommunityIcons name="silverware-fork-knife" size={18} color={colors.primary} />
                </View>
                <View style={styles.memberCopy}>
                  <Text style={styles.memberName}>{member.name}</Text>
                  <Text style={styles.memberId}>{member.restaurant_id}</Text>
                </View>
                <MaterialCommunityIcons name="check-circle" size={19} color={colors.success} />
              </View>
            ))}
          </View>
        </View>
      </View>
    </AppShell>
  );
}

function BillingFact({ icon, label, value }: { icon: keyof typeof MaterialCommunityIcons.glyphMap; label: string; value: string }) {
  return (
    <View style={styles.billingFact}>
      <MaterialCommunityIcons name={icon} size={20} color={colors.primary} />
      <View style={styles.billingFactCopy}>
        <Text style={styles.billingFactLabel}>{label}</Text>
        <Text style={styles.billingFactValue}>{value}</Text>
      </View>
    </View>
  );
}

function PlanComponentRow({
  component,
  currency,
  divider,
}: {
  component: BillingPlanComponent;
  currency: string;
  divider: boolean;
}) {
  const allowance = component.meter_code && component.unit_label
    ? `${formatQuantity(component.included_units)} ${component.unit_label} / mes`
    : 'Incluido en el plan';
  return (
    <View style={[styles.componentRow, divider && styles.rowDivider]}>
      <View style={styles.componentIcon}>
        <MaterialCommunityIcons
          name={componentIcons[component.code] || 'puzzle-outline'}
          size={22}
          color={colors.ink}
        />
      </View>
      <View style={styles.componentMain}>
        <View style={styles.componentTitleRow}>
          <Text style={styles.componentName}>{component.name}</Text>
          {component.is_addon ? <Text style={styles.addonBadge}>ADD-ON</Text> : null}
        </View>
        <Text style={styles.componentAllowance}>{allowance}</Text>
        {component.description ? <Text style={styles.componentDescription}>{component.description}</Text> : null}
      </View>
      <View style={styles.componentPriceBlock}>
        <Text style={styles.componentPrice}>{formatCurrency(component.fixed_fee, currency)}</Text>
        <Text style={styles.componentPriceUnit}>/ mes</Text>
        {component.meter_code ? (
          <Text style={styles.overagePrice}>Exceso {formatCurrency(component.overage_unit_price, currency)} / ud.</Text>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  page: { maxWidth: 920, gap: spacing.xl },
  planHeader: {
    backgroundColor: colors.backgroundDark,
    borderRadius: radius.lg,
    padding: spacing.xxl,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-end',
    flexWrap: 'wrap',
    gap: spacing.xl,
  },
  planHeaderMain: { flex: 1, minWidth: 240, gap: spacing.sm },
  statusRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  statusDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: '#63B68D' },
  statusText: { ...typography.label, color: '#D9D1C5' },
  planName: { ...typography.pageTitle, fontSize: 30, lineHeight: 36, color: colors.white },
  planDescription: { ...typography.body, color: '#D9D1C5', maxWidth: 590 },
  planPriceBlock: { alignItems: 'flex-end' },
  planPrice: { fontFamily: typography.fontFamily, fontSize: 26, lineHeight: 32, fontWeight: '800', color: colors.white },
  planPriceUnit: { ...typography.caption, color: '#D9D1C5' },
  billingStrip: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    borderTopWidth: 1,
    borderBottomWidth: 1,
    borderColor: colors.line,
    paddingVertical: spacing.lg,
    gap: spacing.xl,
  },
  billingFact: { flex: 1, minWidth: 190, flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  billingFactCopy: { gap: 2 },
  billingFactLabel: { ...typography.caption, color: colors.inkSecondary },
  billingFactValue: { ...typography.itemTitle, color: colors.ink },
  section: { borderTopWidth: 2, borderTopColor: colors.ink, paddingTop: spacing.lg },
  sectionHeading: { marginBottom: spacing.md, gap: spacing.xs },
  sectionTitle: { ...typography.sectionTitle, color: colors.ink },
  sectionSubtitle: { ...typography.caption, color: colors.inkSecondary },
  componentRow: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.md, paddingVertical: spacing.lg },
  rowDivider: { borderBottomWidth: 1, borderBottomColor: colors.line },
  componentIcon: {
    width: 44,
    height: 44,
    borderRadius: radius.md,
    backgroundColor: colors.surfaceSubtle,
    alignItems: 'center',
    justifyContent: 'center',
  },
  componentMain: { flex: 1, minWidth: 180, gap: 3 },
  componentTitleRow: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: spacing.sm },
  componentName: { ...typography.itemTitle, color: colors.ink },
  addonBadge: {
    ...typography.badge,
    color: colors.primary,
    backgroundColor: colors.primarySubtle,
    paddingHorizontal: spacing.sm,
    paddingVertical: 3,
    borderRadius: radius.pill,
    overflow: 'hidden',
  },
  componentAllowance: { ...typography.label, color: colors.primary },
  componentDescription: { ...typography.caption, color: colors.inkSecondary },
  componentPriceBlock: { alignItems: 'flex-end', minWidth: 118, gap: 1 },
  componentPrice: { ...typography.itemTitle, color: colors.ink },
  componentPriceUnit: { ...typography.caption, color: colors.inkSecondary },
  overagePrice: { ...typography.badge, color: colors.inkSecondary, marginTop: spacing.xs, textAlign: 'right' },
  memberList: { borderTopWidth: 1, borderTopColor: colors.line },
  memberRow: { minHeight: 68, flexDirection: 'row', alignItems: 'center', gap: spacing.md, borderBottomWidth: 1, borderBottomColor: colors.line },
  memberMark: { width: 36, height: 36, borderRadius: radius.pill, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center' },
  memberCopy: { flex: 1, gap: 2 },
  memberName: { ...typography.itemTitle, color: colors.ink },
  memberId: { ...typography.caption, color: colors.inkSecondary },
});
