import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';

import { AppShell } from '@/components/app-shell';
import { ScreenState } from '@/components/ui';
import { api } from '@/lib/api';
import { colors, radius, shadows, spacing, typography } from '@/theme/tokens';
import type { AnalyticsPeriod, AnalyticsResponse } from '@/types/api';

const periodOptions: { value: AnalyticsPeriod; label: string }[] = [
  { value: 'hoy', label: 'Hoy' },
  { value: 'semana', label: 'Semana' },
  { value: 'mes', label: 'Mes' },
];

const channelLabels: Record<string, { label: string; icon: keyof typeof MaterialCommunityIcons.glyphMap }> = {
  voz: { label: 'Teléfono IA', icon: 'phone-in-talk-outline' },
  whatsapp: { label: 'WhatsApp', icon: 'whatsapp' },
  aplicacion: { label: 'Aplicación', icon: 'account-edit-outline' },
  asistente_textual: { label: 'Asistente', icon: 'robot-outline' },
};

const callStatusLabels: Record<string, string> = {
  completada: 'Completadas',
  transferida: 'Transferidas',
  abandonada: 'Abandonadas',
  error: 'Con error',
  en_curso: 'En curso',
};

export default function AnalyticsScreen() {
  const { width } = useWindowDimensions();
  const compact = width < 720;
  const [period, setPeriod] = useState<AnalyticsPeriod>('semana');
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async (quiet = false) => {
    if (quiet) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      setData(await api.analytics(period, offset));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'No se pudo cargar la analítica.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [offset, period]);

  useFocusEffect(useCallback(() => { load(true); }, [load]));

  const changePeriod = (next: AnalyticsPeriod) => {
    setPeriod(next);
    setOffset(0);
  };

  if (loading && !data) {
    return (
      <AppShell title="Analítica">
        <ScreenState loading title="Preparando el resumen" message="Convirtiendo la actividad del restaurante en datos útiles." />
      </AppShell>
    );
  }

  if (!data || error) {
    return (
      <AppShell title="Analítica">
        <ScreenState
          icon="chart-box-outline"
          title="No pudimos cargar la analítica"
          message={error || 'Todavía no hay datos suficientes para preparar el resumen.'}
          actionLabel="Volver a intentar"
          onAction={() => load()}
        />
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Analítica"
      subtitle="Una lectura operativa del restaurante, sin métricas técnicas."
      refreshing={refreshing}
      onRefresh={() => load(true)}
    >
      <View style={styles.page}>
        <View style={[styles.toolbar, compact && styles.toolbarCompact]}>
          <View style={styles.periodTabs}>
            {periodOptions.map((option) => {
              const active = period === option.value;
              return (
                <Pressable
                  key={option.value}
                  onPress={() => changePeriod(option.value)}
                  accessibilityRole="tab"
                  accessibilityState={{ selected: active }}
                  style={({ pressed }) => [styles.periodTab, active && styles.periodTabActive, pressed && styles.pressed]}
                >
                  <Text style={[styles.periodTabText, active && styles.periodTabTextActive]}>{option.label}</Text>
                </Pressable>
              );
            })}
          </View>
          <View style={styles.periodNavigator}>
            <Pressable
              onPress={() => setOffset((value) => Math.max(-24, value - 1))}
              style={({ pressed }) => [styles.navButton, pressed && styles.pressed]}
              accessibilityRole="button"
              accessibilityLabel="Periodo anterior"
            >
              <MaterialCommunityIcons name="chevron-left" size={21} color={colors.ink} />
            </Pressable>
            <Text style={styles.periodLabel}>{data.etiqueta}</Text>
            <Pressable
              disabled={offset === 0}
              onPress={() => setOffset((value) => Math.min(0, value + 1))}
              style={({ pressed }) => [styles.navButton, offset === 0 && styles.navButtonDisabled, pressed && offset !== 0 && styles.pressed]}
              accessibilityRole="button"
              accessibilityLabel="Periodo siguiente"
            >
              <MaterialCommunityIcons name="chevron-right" size={21} color={offset === 0 ? colors.mutedLight : colors.ink} />
            </Pressable>
          </View>
        </View>

        <SummaryHero insights={data.insights} />

        <View style={styles.metricGrid}>
          <MetricCard icon="calendar-check-outline" label="Reservas recibidas" value={data.actividad.reservas_recibidas} change={data.comparacion.reservas_recibidas} />
          <MetricCard icon="account-group-outline" label="Personas reservadas" value={data.actividad.personas_recibidas} change={data.comparacion.personas_recibidas} />
          <MetricCard icon="calendar-remove-outline" label="Cancelaciones" value={data.actividad.cancelaciones} change={data.comparacion.cancelaciones} negativeWhenUp />
          <MetricCard icon="phone-in-talk-outline" label="Llamadas atendidas" value={data.llamadas.total} change={data.comparacion.llamadas} />
          <MetricCard icon="creation-outline" label="Reservas por Alchify" value={data.actividad.reservas_alchify} change={data.comparacion.reservas_alchify} />
        </View>

        <Section title="Carga de servicio" subtitle="Reservas que realmente están programadas dentro del periodo seleccionado.">
          <View style={styles.serviceStrip}>
            <SmallStat icon="account-multiple" value={data.servicio.personas_programadas} label="comensales previstos" />
            <SmallStat icon="calendar-blank-outline" value={data.servicio.reservas_programadas} label="reservas programadas" />
            <SmallStat icon="account-multiple-plus-outline" value={formatDecimal(data.servicio.tamano_medio_grupo)} label="personas por reserva" />
            <SmallStat icon="account-heart-outline" value={data.servicio.clientes_recurrentes} label="clientes recurrentes" />
          </View>
          <View style={styles.chartCard}>
            <View style={styles.chartHeading}>
              <View>
                <Text style={styles.chartTitle}>Demanda del periodo</Text>
                <Text style={styles.chartSubtitle}>Comensales previstos y número de reservas.</Text>
              </View>
              <View style={styles.legend}>
                <View style={styles.legendDot} />
                <Text style={styles.legendText}>Personas</Text>
              </View>
            </View>
            <DemandChart data={data} />
          </View>
          <View style={styles.twoColumns}>
            <HighlightCard
              icon="calendar-star"
              eyebrow="Día con más demanda"
              value={data.servicio.dia_punta ? formatDay(data.servicio.dia_punta.fecha, data.timezone) : 'Sin datos'}
              detail={data.servicio.dia_punta ? `${data.servicio.dia_punta.personas} personas · ${data.servicio.dia_punta.reservas} reservas` : 'Todavía no hay reservas programadas.'}
            />
            <HighlightCard
              icon="clock-fast"
              eyebrow="Hora más solicitada"
              value={data.servicio.hora_punta?.hora || 'Sin datos'}
              detail={data.servicio.hora_punta ? `${data.servicio.hora_punta.personas} personas · ${data.servicio.hora_punta.reservas} reservas` : 'Todavía no hay una franja destacada.'}
            />
          </View>
          {data.servicio.zonas.length > 1 ? (
            <BreakdownCard
              title="Demanda por zona"
              subtitle="Distribución de comensales entre las zonas del restaurante."
              rows={data.servicio.zonas.map((item) => ({ key: item.ubicacion_id, label: item.nombre, value: item.personas, detail: `${item.reservas} reservas` }))}
            />
          ) : null}
        </Section>

        <Section title="Cómo llegan tus reservas" subtitle="Nuevas reservas registradas durante el periodo, agrupadas por el canal que las gestionó.">
          {data.actividad.canales.length ? (
            <View style={styles.channelGrid}>
              {data.actividad.canales.map((item) => {
                const meta = channelLabels[item.origen] || { label: item.origen, icon: 'dots-horizontal' as const };
                const share = data.actividad.reservas_recibidas ? Math.round(item.reservas / data.actividad.reservas_recibidas * 100) : 0;
                return (
                  <View key={item.origen} style={styles.channelCard}>
                    <View style={styles.channelIcon}><MaterialCommunityIcons name={meta.icon} size={21} color={colors.primary} /></View>
                    <Text style={styles.channelName}>{meta.label}</Text>
                    <Text style={styles.channelValue}>{item.reservas}</Text>
                    <Text style={styles.channelDetail}>{share}% · {item.personas} personas</Text>
                    <View style={styles.progressTrack}><View style={[styles.progressFill, { width: `${share}%` as `${number}%` }]} /></View>
                  </View>
                );
              })}
            </View>
          ) : <EmptyInline message="No se han registrado nuevas reservas en este periodo." />}
        </Section>

        <Section title="Alchify por teléfono" subtitle="Trabajo telefónico que el asistente ha absorbido por el restaurante.">
          <View style={styles.callHero}>
            <View style={styles.callHeroMain}>
              <View style={styles.callIcon}><MaterialCommunityIcons name="phone-in-talk" size={25} color={colors.white} /></View>
              <View>
                <Text style={styles.callHeroValue}>{formatMinutes(data.llamadas.minutos_atendidos)}</Text>
                <Text style={styles.callHeroLabel}>de atención telefónica</Text>
              </View>
            </View>
            <View style={styles.callHeroSide}>
              <Text style={styles.callConversion}>{formatDecimal(data.llamadas.conversion_reserva)}%</Text>
              <Text style={styles.callConversionLabel}>conversión a reserva</Text>
            </View>
          </View>
          <View style={styles.callMetrics}>
            <SmallStat icon="calendar-plus" value={data.llamadas.reservas_creadas} label="reservas creadas" />
            <SmallStat icon="calendar-edit" value={data.llamadas.modificaciones} label="modificaciones" />
            <SmallStat icon="calendar-remove" value={data.llamadas.cancelaciones} label="cancelaciones" />
            <SmallStat icon="phone-forward-outline" value={data.llamadas.transferidas} label="transferencias" />
            <SmallStat icon="weather-night" value={data.llamadas.fuera_de_horario} label="fuera de horario" />
            <SmallStat icon="timer-outline" value={formatDuration(data.llamadas.duracion_media_segundos)} label="duración media" />
          </View>
          {data.llamadas.estados.length ? (
            <BreakdownCard
              title="Resultado de las llamadas"
              subtitle="Cómo terminaron las llamadas atendidas durante el periodo."
              rows={data.llamadas.estados.map((item) => ({ key: item.estado, label: callStatusLabels[item.estado] || item.estado, value: item.total, detail: '' }))}
            />
          ) : <EmptyInline message="No hay llamadas registradas en este periodo." />}
        </Section>
      </View>
    </AppShell>
  );
}

function SummaryHero({ insights }: { insights: string[] }) {
  return (
    <View style={styles.summaryHero}>
      <View style={styles.summaryIcon}><MaterialCommunityIcons name="lightbulb-on-outline" size={22} color={colors.primary} /></View>
      <View style={styles.summaryCopy}>
        <Text style={styles.summaryEyebrow}>Resumen del periodo</Text>
        {insights.map((item, index) => <Text key={`${index}-${item}`} style={styles.summaryText}>{item}</Text>)}
      </View>
    </View>
  );
}

function MetricCard({ icon, label, value, change, negativeWhenUp = false }: {
  icon: keyof typeof MaterialCommunityIcons.glyphMap;
  label: string;
  value: number;
  change: number | null;
  negativeWhenUp?: boolean;
}) {
  const positive = change !== null && (negativeWhenUp ? change <= 0 : change >= 0);
  const tone = change === null || change === 0 ? colors.muted : positive ? colors.success : colors.danger;
  return (
    <View style={styles.metricCard}>
      <View style={styles.metricTop}>
        <View style={styles.metricIcon}><MaterialCommunityIcons name={icon} size={20} color={colors.primary} /></View>
        <ComparisonBadge value={change} tone={tone} />
      </View>
      <Text style={styles.metricValue}>{value}</Text>
      <Text style={styles.metricLabel}>{label}</Text>
    </View>
  );
}

function ComparisonBadge({ value, tone }: { value: number | null; tone: string }) {
  if (value === null) return <Text style={styles.metricComparisonMuted}>Sin base previa</Text>;
  const prefix = value > 0 ? '+' : '';
  return <Text style={[styles.metricComparison, { color: tone }]}>{prefix}{formatDecimal(value)}%</Text>;
}

function Section({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <View style={styles.section}>
      <View style={styles.sectionHeading}>
        <Text style={styles.sectionTitle}>{title}</Text>
        <Text style={styles.sectionSubtitle}>{subtitle}</Text>
      </View>
      {children}
    </View>
  );
}

function SmallStat({ icon, value, label }: { icon: keyof typeof MaterialCommunityIcons.glyphMap; value: string | number; label: string }) {
  return (
    <View style={styles.smallStat}>
      <MaterialCommunityIcons name={icon} size={19} color={colors.primary} />
      <View style={styles.smallStatCopy}>
        <Text style={styles.smallStatValue}>{value}</Text>
        <Text style={styles.smallStatLabel}>{label}</Text>
      </View>
    </View>
  );
}

function DemandChart({ data }: { data: AnalyticsResponse }) {
  const points = data.servicio.evolucion;
  const max = Math.max(1, ...points.map((item) => item.personas));
  const wide = points.length > 12;
  if (!points.some((item) => item.personas > 0)) return <EmptyInline message="No hay reservas programadas para dibujar la demanda." />;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chartScroll}>
      {points.map((item) => {
        const height = item.personas ? Math.max(5, Math.round(item.personas / max * 138)) : 2;
        return (
          <View key={item.clave} style={[styles.chartColumn, wide && styles.chartColumnNarrow]}>
            <Text style={styles.chartValue}>{item.personas || ''}</Text>
            <View style={styles.chartBarTrack}>
              <View style={[styles.chartBar, { height }]} />
            </View>
            <Text numberOfLines={1} style={styles.chartAxis}>{formatAxisLabel(item.etiqueta, data.periodo)}</Text>
            <Text style={styles.chartReservations}>{item.reservas ? `${item.reservas} r.` : ''}</Text>
          </View>
        );
      })}
    </ScrollView>
  );
}

function HighlightCard({ icon, eyebrow, value, detail }: {
  icon: keyof typeof MaterialCommunityIcons.glyphMap; eyebrow: string; value: string; detail: string;
}) {
  return (
    <View style={styles.highlightCard}>
      <View style={styles.highlightIcon}><MaterialCommunityIcons name={icon} size={22} color={colors.primary} /></View>
      <Text style={styles.highlightEyebrow}>{eyebrow}</Text>
      <Text style={styles.highlightValue}>{value}</Text>
      <Text style={styles.highlightDetail}>{detail}</Text>
    </View>
  );
}

function BreakdownCard({ title, subtitle, rows }: { title: string; subtitle: string; rows: { key: string; label: string; value: number; detail: string }[] }) {
  const max = Math.max(1, ...rows.map((item) => item.value));
  return (
    <View style={styles.breakdownCard}>
      <Text style={styles.chartTitle}>{title}</Text>
      <Text style={styles.chartSubtitle}>{subtitle}</Text>
      <View style={styles.breakdownList}>
        {rows.map((item) => (
          <View key={item.key} style={styles.breakdownRow}>
            <View style={styles.breakdownTop}>
              <Text style={styles.breakdownLabel}>{item.label}</Text>
              <Text style={styles.breakdownValue}>{item.value}{item.detail ? <Text style={styles.breakdownDetail}> · {item.detail}</Text> : null}</Text>
            </View>
            <View style={styles.breakdownTrack}><View style={[styles.breakdownFill, { width: `${item.value / max * 100}%` as `${number}%` }]} /></View>
          </View>
        ))}
      </View>
    </View>
  );
}

function EmptyInline({ message }: { message: string }) {
  return (
    <View style={styles.emptyInline}>
      <MaterialCommunityIcons name="chart-line-variant" size={20} color={colors.muted} />
      <Text style={styles.emptyInlineText}>{message}</Text>
    </View>
  );
}

function formatDecimal(value: number) {
  return Number.isInteger(value) ? String(value) : value.toLocaleString('es-ES', { maximumFractionDigits: 1 });
}

function formatMinutes(value: number) {
  if (value < 60) return `${formatDecimal(value)} min`;
  const hours = Math.floor(value / 60);
  const minutes = Math.round(value % 60);
  return minutes ? `${hours} h ${minutes} min` : `${hours} h`;
}

function formatDuration(seconds: number) {
  const total = Math.round(seconds);
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return minutes ? `${minutes}m ${rest}s` : `${rest}s`;
}

function formatDay(value: string, timezone: string) {
  const [year, month, day] = value.split('-').map(Number);
  return new Intl.DateTimeFormat('es-ES', { weekday: 'long', day: 'numeric', month: 'short', timeZone: timezone })
    .format(new Date(Date.UTC(year, month - 1, day, 12)));
}

function formatAxisLabel(value: string, period: AnalyticsPeriod) {
  if (period === 'hoy') return value;
  const [year, month, day] = value.split('-').map(Number);
  const date = new Date(Date.UTC(year, month - 1, day, 12));
  if (period === 'semana') return new Intl.DateTimeFormat('es-ES', { weekday: 'short', day: 'numeric', timeZone: 'UTC' }).format(date).replace('.', '');
  return String(day);
}

const styles = StyleSheet.create({
  page: { maxWidth: 1120, gap: spacing.xxl },
  pressed: { opacity: 0.72 },
  toolbar: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: spacing.lg },
  toolbarCompact: { alignItems: 'stretch', flexDirection: 'column' },
  periodTabs: { flexDirection: 'row', backgroundColor: colors.surfaceSubtle, borderRadius: radius.md, padding: 3, alignSelf: 'flex-start' },
  periodTab: { minHeight: 40, paddingHorizontal: spacing.lg, alignItems: 'center', justifyContent: 'center', borderRadius: radius.sm },
  periodTabActive: { backgroundColor: colors.surface, ...shadows.sm },
  periodTabText: { ...typography.label, color: colors.muted },
  periodTabTextActive: { color: colors.ink },
  periodNavigator: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  navButton: { width: 40, height: 40, borderRadius: radius.md, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.surface, alignItems: 'center', justifyContent: 'center' },
  navButtonDisabled: { backgroundColor: colors.surfaceSubtle },
  periodLabel: { ...typography.label, color: colors.inkSecondary, minWidth: 112, textAlign: 'center' },
  summaryHero: { backgroundColor: colors.backgroundDark, borderRadius: radius.xl, padding: spacing.xxl, flexDirection: 'row', gap: spacing.lg, ...shadows.md },
  summaryIcon: { width: 44, height: 44, borderRadius: radius.md, backgroundColor: colors.surfaceDark, borderWidth: 1, borderColor: colors.borderDark, alignItems: 'center', justifyContent: 'center' },
  summaryCopy: { flex: 1, gap: spacing.sm },
  summaryEyebrow: { ...typography.badge, color: colors.primary, textTransform: 'uppercase', letterSpacing: 0.8 },
  summaryText: { fontFamily: typography.fontFamily, fontSize: 15, lineHeight: 21, fontWeight: '600', color: '#F5F1EA' },
  metricGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  metricCard: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, padding: spacing.lg, minWidth: 174, flexGrow: 1, flexBasis: 190, ...shadows.sm },
  metricTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: spacing.sm, marginBottom: spacing.lg },
  metricIcon: { width: 38, height: 38, borderRadius: radius.md, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center' },
  metricComparison: { ...typography.badge },
  metricComparisonMuted: { ...typography.badge, color: colors.muted },
  metricValue: { fontFamily: typography.fontFamily, fontSize: 31, lineHeight: 36, fontWeight: '800', color: colors.ink, fontVariant: ['tabular-nums'] },
  metricLabel: { ...typography.captionMedium, color: colors.inkSecondary, marginTop: spacing.xs },
  section: { borderTopWidth: 2, borderTopColor: colors.ink, paddingTop: spacing.lg, gap: spacing.lg },
  sectionHeading: { gap: spacing.xs },
  sectionTitle: { ...typography.sectionTitle, color: colors.ink },
  sectionSubtitle: { ...typography.caption, color: colors.muted, maxWidth: 680 },
  serviceStrip: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  smallStat: { minWidth: 180, flexGrow: 1, flexBasis: 210, flexDirection: 'row', alignItems: 'center', gap: spacing.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: radius.md, padding: spacing.md },
  smallStatCopy: { flex: 1 },
  smallStatValue: { ...typography.itemTitle, color: colors.ink, fontVariant: ['tabular-nums'] },
  smallStatLabel: { ...typography.caption, color: colors.muted },
  chartCard: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, padding: spacing.lg, ...shadows.sm },
  chartHeading: { flexDirection: 'row', alignItems: 'flex-start', justifyContent: 'space-between', gap: spacing.lg, marginBottom: spacing.lg },
  chartTitle: { ...typography.itemTitle, color: colors.ink },
  chartSubtitle: { ...typography.caption, color: colors.muted, marginTop: 2 },
  legend: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  legendDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.primary },
  legendText: { ...typography.badge, color: colors.muted },
  chartScroll: { minWidth: '100%', alignItems: 'flex-end', paddingTop: spacing.sm, paddingBottom: spacing.xs, gap: spacing.xs },
  chartColumn: { width: 48, alignItems: 'center' },
  chartColumnNarrow: { width: 28 },
  chartValue: { ...typography.badge, color: colors.inkSecondary, height: 17 },
  chartBarTrack: { width: '70%', height: 144, borderRadius: radius.sm, backgroundColor: colors.surfaceSubtle, justifyContent: 'flex-end', overflow: 'hidden' },
  chartBar: { width: '100%', backgroundColor: colors.primary, borderTopLeftRadius: radius.sm, borderTopRightRadius: radius.sm },
  chartAxis: { ...typography.badge, color: colors.inkSecondary, marginTop: spacing.xs, width: '100%', textAlign: 'center' },
  chartReservations: { fontFamily: typography.fontFamily, fontSize: 9, lineHeight: 12, fontWeight: '600', color: colors.muted, height: 12 },
  twoColumns: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  highlightCard: { minWidth: 260, flex: 1, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, padding: spacing.lg },
  highlightIcon: { width: 42, height: 42, borderRadius: radius.md, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center', marginBottom: spacing.lg },
  highlightEyebrow: { ...typography.badge, color: colors.muted, textTransform: 'uppercase' },
  highlightValue: { fontFamily: typography.fontFamily, fontSize: 23, lineHeight: 29, fontWeight: '800', color: colors.ink, marginTop: spacing.xs, textTransform: 'capitalize' },
  highlightDetail: { ...typography.caption, color: colors.inkSecondary, marginTop: spacing.xs },
  breakdownCard: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, padding: spacing.lg },
  breakdownList: { gap: spacing.lg, marginTop: spacing.xl },
  breakdownRow: { gap: spacing.sm },
  breakdownTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', gap: spacing.md },
  breakdownLabel: { ...typography.bodyMedium, color: colors.ink, flex: 1 },
  breakdownValue: { ...typography.label, color: colors.ink, fontVariant: ['tabular-nums'] },
  breakdownDetail: { ...typography.caption, color: colors.muted },
  breakdownTrack: { height: 7, borderRadius: radius.pill, backgroundColor: colors.surfaceSubtle, overflow: 'hidden' },
  breakdownFill: { height: '100%', borderRadius: radius.pill, backgroundColor: colors.primary },
  channelGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  channelCard: { minWidth: 190, flexGrow: 1, flexBasis: 220, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderRadius: radius.lg, padding: spacing.lg },
  channelIcon: { width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.primarySubtle, alignItems: 'center', justifyContent: 'center', marginBottom: spacing.md },
  channelName: { ...typography.captionMedium, color: colors.inkSecondary },
  channelValue: { fontFamily: typography.fontFamily, fontSize: 28, lineHeight: 34, fontWeight: '800', color: colors.ink, marginTop: spacing.xs },
  channelDetail: { ...typography.caption, color: colors.muted, marginBottom: spacing.md },
  progressTrack: { height: 6, borderRadius: radius.pill, backgroundColor: colors.surfaceSubtle, overflow: 'hidden' },
  progressFill: { height: '100%', borderRadius: radius.pill, backgroundColor: colors.primary },
  callHero: { backgroundColor: colors.primary, borderRadius: radius.xl, padding: spacing.xl, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: spacing.xl },
  callHeroMain: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  callIcon: { width: 48, height: 48, borderRadius: radius.md, backgroundColor: 'rgba(255,255,255,0.16)', alignItems: 'center', justifyContent: 'center' },
  callHeroValue: { fontFamily: typography.fontFamily, fontSize: 27, lineHeight: 32, fontWeight: '800', color: colors.white },
  callHeroLabel: { ...typography.captionMedium, color: '#FBE9DC' },
  callHeroSide: { alignItems: 'flex-end' },
  callConversion: { fontFamily: typography.fontFamily, fontSize: 24, lineHeight: 28, fontWeight: '800', color: colors.white },
  callConversionLabel: { ...typography.caption, color: '#FBE9DC' },
  callMetrics: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  emptyInline: { minHeight: 82, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: spacing.sm, backgroundColor: colors.surfaceSubtle, borderRadius: radius.md, padding: spacing.lg },
  emptyInlineText: { ...typography.captionMedium, color: colors.muted, textAlign: 'center' },
});
