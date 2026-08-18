import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router, usePathname } from 'expo-router';
import { useEffect, useState } from 'react';
import { AppState, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { colors, radius, spacing, touchTarget } from '@/theme/tokens';
import { api } from '@/lib/api';

const items = [
  { href: '/agenda', label: 'Agenda', icon: 'calendar-blank-outline' },
  { href: '/notificaciones', label: 'Avisos', icon: 'bell-outline' },
  { href: '/cuenta', label: 'Cuenta', icon: 'account-outline' },
] as const;

export function AppShell({ children, title, subtitle, unread = 0, scroll = true }: {
  children: React.ReactNode; title: string; subtitle?: string; unread?: number; scroll?: boolean;
}) {
  const { width } = useWindowDimensions();
  const compact = width < 760;
  const insets = useSafeAreaInsets();
  const pathname = usePathname();
  const [liveUnread, setLiveUnread] = useState(unread);
  useEffect(() => {
    const load = () => api.unreadCount().then((value) => setLiveUnread(value.no_leidas)).catch(() => undefined);
    load();
    const timer = setInterval(load, 30_000);
    const state = AppState.addEventListener('change', (value) => { if (value === 'active') load(); });
    return () => { clearInterval(timer); state.remove(); };
  }, [pathname]);
  const displayedUnread = pathname === '/notificaciones' ? unread : liveUnread;
  const content = (
    <View style={[styles.content, compact ? styles.contentCompact : styles.contentWide]}>
      <View style={styles.heading}>
        <Text style={styles.title}>{title}</Text>
        {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
      </View>
      {children}
    </View>
  );

  return (
    <View style={styles.root}>
      {!compact ? <NavigationRail pathname={pathname} unread={displayedUnread} /> : null}
      <View style={styles.main}>
        {compact ? (
          <View style={[styles.mobileHeader, { paddingTop: Math.max(insets.top, spacing.md) }]}>
            <Text style={styles.wordmark}>ALCHIFY</Text>
            <Text style={styles.mode}>OPERATE</Text>
          </View>
        ) : null}
        {scroll ? <ScrollView contentContainerStyle={styles.scroll}>{content}</ScrollView> : content}
        {compact ? <BottomNavigation pathname={pathname} unread={displayedUnread} bottom={insets.bottom} /> : null}
      </View>
    </View>
  );
}

function NavigationRail({ pathname, unread }: { pathname: string; unread: number }) {
  return (
    <View style={styles.rail}>
      <View><Text style={styles.wordmark}>ALCHIFY</Text><Text style={styles.railCaption}>Sala y reservas</Text></View>
      <View style={styles.railItems}>{items.map((item) => <NavItem key={item.href} {...item} active={pathname === item.href} unread={item.href === '/notificaciones' ? unread : 0} />)}</View>
      <Text style={styles.mode}>OPERATE</Text>
    </View>
  );
}

function BottomNavigation({ pathname, unread, bottom }: { pathname: string; unread: number; bottom: number }) {
  return (
    <View style={[styles.bottom, { paddingBottom: Math.max(bottom, spacing.sm) }]}>
      {items.map((item) => <NavItem key={item.href} {...item} active={pathname === item.href} unread={item.href === '/notificaciones' ? unread : 0} compact />)}
    </View>
  );
}

function NavItem({ href, label, icon, active, unread, compact }: {
  href: string; label: string; icon: keyof typeof MaterialCommunityIcons.glyphMap; active: boolean; unread: number; compact?: boolean;
}) {
  return (
      <Pressable onPress={() => router.navigate(href as '/agenda')} style={[styles.navItem, compact && styles.navItemCompact, active && styles.navActive]} accessibilityRole="link" accessibilityState={{ selected: active }} aria-current={active ? 'page' : undefined}>
        <View>
          <MaterialCommunityIcons name={icon} size={24} color={active ? colors.copper : colors.ivoryDeep} />
          {unread > 0 ? <View style={styles.badge}><Text style={styles.badgeText}>{unread > 99 ? '99+' : unread}</Text></View> : null}
        </View>
        <Text style={[styles.navLabel, active && styles.navLabelActive]}>{label}</Text>
      </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, flexDirection: 'row', backgroundColor: colors.ivory },
  main: { flex: 1 },
  rail: { width: 224, backgroundColor: colors.charcoal, padding: spacing.xl, justifyContent: 'space-between' },
  railCaption: { color: colors.ivoryDeep, opacity: 0.7, marginTop: spacing.xs, fontSize: 13 },
  railItems: { gap: spacing.sm },
  wordmark: { color: colors.ivory, fontWeight: '900', fontSize: 21, letterSpacing: 1.4 },
  mode: { color: colors.ivoryDeep, fontSize: 11, fontWeight: '800', letterSpacing: 1.8 },
  mobileHeader: { minHeight: 68, backgroundColor: colors.charcoal, paddingHorizontal: spacing.lg, paddingBottom: spacing.md, flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between' },
  scroll: { flexGrow: 1 },
  content: { width: '100%', alignSelf: 'center', paddingBottom: 104 },
  contentCompact: { padding: spacing.lg },
  contentWide: { maxWidth: 1160, paddingHorizontal: spacing.xxl, paddingVertical: 40 },
  heading: { marginBottom: spacing.xl, gap: spacing.xs },
  title: { color: colors.ink, fontSize: 32, lineHeight: 38, fontWeight: '900', letterSpacing: -0.8 },
  subtitle: { color: colors.muted, fontSize: 15, lineHeight: 21 },
  bottom: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', backgroundColor: colors.charcoal, borderTopWidth: 1, borderTopColor: colors.charcoalSoft, paddingTop: spacing.sm, paddingHorizontal: spacing.sm },
  navItem: { minHeight: touchTarget, borderRadius: radius.md, flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingHorizontal: spacing.md },
  navItemCompact: { flex: 1, flexDirection: 'column', justifyContent: 'center', gap: 2, paddingHorizontal: spacing.xs },
  navActive: { backgroundColor: colors.charcoalSoft },
  navLabel: { color: colors.ivoryDeep, fontSize: 14, fontWeight: '600' },
  navLabelActive: { color: colors.white },
  badge: { position: 'absolute', top: -7, right: -12, minWidth: 19, height: 19, paddingHorizontal: 4, borderRadius: radius.pill, backgroundColor: colors.copper, alignItems: 'center', justifyContent: 'center' },
  badgeText: { color: colors.white, fontSize: 10, fontWeight: '900' },
});
