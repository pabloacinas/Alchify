import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router, usePathname } from 'expo-router';
import { useEffect, useState } from 'react';
import {
  AppState,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
  useWindowDimensions,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { colors, radius, shadows, spacing, touchTarget, typography } from '@/theme/tokens';
import { api } from '@/lib/api';

const navItems = [
  { href: '/agenda', label: 'Agenda', icon: 'calendar-month-outline' as const, activeIcon: 'calendar-month' as const },
  { href: '/notificaciones', label: 'Avisos', icon: 'bell-outline' as const, activeIcon: 'bell' as const },
  { href: '/cuenta', label: 'Cuenta', icon: 'storefront-outline' as const, activeIcon: 'storefront' as const },
] as const;

export function BrandLogo({ size = 32, textVariant = 'light' }: { size?: number; textVariant?: 'light' | 'dark' }) {
  return (
    <View style={styles.brandLogoRow}>
      <Image
        source={require('@/../assets/images/LogoCircular.png')}
        style={{ width: size, height: size, borderRadius: size / 2 }}
        resizeMode="contain"
      />
      <Text style={[styles.brandLogoText, textVariant === 'dark' && styles.brandLogoTextDark]}>
        Alchi<Text style={styles.brandLogoHighlight}>fy</Text>
      </Text>
    </View>
  );
}

export function AppShell({
  children,
  title,
  subtitle,
  headerRight,
  unread = 0,
  scroll = true,
  backAction,
}: {
  children: React.ReactNode;
  title: string;
  subtitle?: string;
  headerRight?: React.ReactNode;
  unread?: number;
  scroll?: boolean;
  backAction?: () => void;
}) {
  const { width } = useWindowDimensions();
  const compact = width < 840;
  const insets = useSafeAreaInsets();
  const pathname = usePathname();
  const [liveUnread, setLiveUnread] = useState(unread);

  useEffect(() => {
    const load = () =>
      api
        .unreadCount()
        .then((value) => setLiveUnread(value.no_leidas))
        .catch(() => undefined);
    load();
    const timer = setInterval(load, 30_000);
    const state = AppState.addEventListener('change', (value) => {
      if (value === 'active') load();
    });
    return () => {
      clearInterval(timer);
      state.remove();
    };
  }, [pathname]);

  const displayedUnread = pathname === '/notificaciones' ? unread : liveUnread;

  const content = (
    <View style={[styles.content, compact ? styles.contentCompact : styles.contentWide]}>
      {/* Page Header (Title & Subtitle & Actions) */}
      <View style={styles.pageHeader}>
        {backAction ? (
          <Pressable
            onPress={backAction}
            accessibilityRole="button"
            accessibilityLabel="Volver"
            style={({ pressed }) => [styles.backBtn, pressed && styles.pressed]}
          >
            <MaterialCommunityIcons name="arrow-left" size={22} color={colors.ink} />
            <Text style={styles.backBtnText}>Volver</Text>
          </Pressable>
        ) : null}

        <View style={styles.headerTextWrap}>
          <View style={styles.titleRow}>
            <Text style={styles.pageTitle}>{title}</Text>
            {headerRight ? <View style={styles.headerRightWrap}>{headerRight}</View> : null}
          </View>
          {subtitle ? <Text style={styles.pageSubtitle}>{subtitle}</Text> : null}
        </View>
      </View>

      {/* Main Body */}
      {children}
    </View>
  );

  return (
    <View style={styles.root}>
      {/* Desktop Sidebar */}
      {!compact ? <Sidebar pathname={pathname} unread={displayedUnread} /> : null}

      <View style={styles.main}>
        {/* Mobile Slim Header */}
        {compact ? (
          <View style={[styles.mobileHeader, { paddingTop: Math.max(insets.top, 12) }]}>
            <View style={styles.mobileBrand}>
              <BrandLogo size={26} textVariant="light" />
              <View style={styles.mobileDot} />
              <Text style={styles.mobileRestaurant}>Alchi Burger</Text>
            </View>
            {pathname !== '/notificaciones' && displayedUnread > 0 ? (
              <Pressable
                onPress={() => router.navigate('/notificaciones')}
                style={styles.mobileBellBtn}
                accessibilityRole="button"
                accessibilityLabel={`${displayedUnread} avisos nuevos`}
              >
                <MaterialCommunityIcons name="bell" size={18} color={colors.primary} />
                <View style={styles.mobileBadge}>
                  <Text style={styles.mobileBadgeText}>{displayedUnread > 9 ? '9+' : displayedUnread}</Text>
                </View>
              </Pressable>
            ) : null}
          </View>
        ) : null}

        {/* Content Scroll View */}
        {scroll ? (
          <ScrollView
            style={styles.scroll}
            contentContainerStyle={[
              styles.scrollContainer,
              compact && { paddingBottom: Math.max(insets.bottom, 16) + 84 },
            ]}
            showsVerticalScrollIndicator={false}
          >
            {content}
          </ScrollView>
        ) : (
          content
        )}

        {/* Mobile Bottom Bar */}
        {compact ? (
          <BottomNav
            pathname={pathname}
            unread={displayedUnread}
            bottomInset={insets.bottom}
          />
        ) : null}
      </View>
    </View>
  );
}

// ==========================================
// DESKTOP SIDEBAR
// ==========================================

function Sidebar({ pathname, unread }: { pathname: string; unread: number }) {
  return (
    <View style={styles.sidebar}>
      {/* Brand & Account */}
      <View style={styles.sidebarHeader}>
        <BrandLogo size={36} textVariant="light" />
        <View style={styles.sidebarAccountBadge}>
          <MaterialCommunityIcons name="store" size={14} color={colors.primary} style={{ marginRight: 6 }} />
          <Text style={styles.sidebarAccountName} numberOfLines={1}>
            Alchi Burger
          </Text>
        </View>
      </View>

      {/* Nav List */}
      <View style={styles.sidebarNav}>
        {navItems.map((item) => {
          const active = pathname === item.href || (item.href === '/agenda' && pathname === '/');
          const count = item.href === '/notificaciones' ? unread : 0;
          return (
            <Pressable
              key={item.href}
              onPress={() => router.navigate(item.href as '/agenda')}
              accessibilityRole="link"
              accessibilityState={{ selected: active }}
              style={({ pressed }) => [
                styles.sidebarNavItem,
                active && styles.sidebarNavActive,
                pressed && !active && styles.sidebarNavPressed,
              ]}
            >
              <MaterialCommunityIcons
                name={active ? item.activeIcon : item.icon}
                size={22}
                color={active ? colors.primary : colors.muted}
                style={styles.sidebarNavIcon}
              />
              <Text style={[styles.sidebarNavText, active && styles.sidebarNavTextActive]}>
                {item.label}
              </Text>
              {count > 0 ? (
                <View style={styles.sidebarBadge}>
                  <Text style={styles.sidebarBadgeText}>{count > 99 ? '99+' : count}</Text>
                </View>
              ) : null}
            </Pressable>
          );
        })}
      </View>

      {/* Sidebar minimal brand mark */}
      <View style={styles.sidebarFooter}>
        <Text style={styles.sidebarFooterText}>Gestión de sala</Text>
      </View>
    </View>
  );
}

// ==========================================
// MOBILE BOTTOM NAVIGATION
// ==========================================

function BottomNav({
  pathname,
  unread,
  bottomInset,
}: {
  pathname: string;
  unread: number;
  bottomInset: number;
}) {
  return (
    <View
      style={[
        styles.bottomNav,
        { paddingBottom: Math.max(bottomInset, 10) },
      ]}
    >
      {navItems.map((item) => {
        const active = pathname === item.href || (item.href === '/agenda' && pathname === '/');
        const count = item.href === '/notificaciones' ? unread : 0;

        return (
          <Pressable
            key={item.href}
            onPress={() => router.navigate(item.href as '/agenda')}
            accessibilityRole="tab"
            accessibilityState={{ selected: active }}
            style={({ pressed }) => [
              styles.bottomNavItem,
              pressed && styles.bottomNavItemPressed,
            ]}
          >
            <View style={[styles.bottomIconWrap, active && styles.bottomIconWrapActive]}>
              <MaterialCommunityIcons
                name={active ? item.activeIcon : item.icon}
                size={22}
                color={active ? colors.primary : '#A39D95'}
              />
              {count > 0 ? (
                <View style={styles.bottomBadge}>
                  <Text style={styles.bottomBadgeText}>{count > 99 ? '99+' : count}</Text>
                </View>
              ) : null}
            </View>
            <Text style={[styles.bottomNavLabel, active && styles.bottomNavLabelActive]}>
              {item.label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

// ==========================================
// STYLES
// ==========================================

const styles = StyleSheet.create({
  root: {
    flex: 1,
    flexDirection: 'row',
    backgroundColor: colors.background,
  },
  main: {
    flex: 1,
    flexDirection: 'column',
    minWidth: 0,
  },

  // Brand Logo component
  brandLogoRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 9,
  },
  brandLogoText: {
    fontFamily: typography.brandFontFamily,
    fontSize: 22,
    fontWeight: '800',
    color: colors.white,
    letterSpacing: -0.5,
  },
  brandLogoTextDark: {
    color: colors.ink,
  },
  brandLogoHighlight: {
    color: colors.primary,
  },

  // Desktop Sidebar
  sidebar: {
    width: 240,
    backgroundColor: colors.backgroundDark,
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.xl,
    paddingBottom: spacing.lg,
    justifyContent: 'space-between',
    borderRightWidth: 1,
    borderRightColor: colors.borderDark,
  },
  sidebarHeader: {
    gap: spacing.md,
    marginBottom: spacing.xl,
  },
  sidebarAccountBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surfaceDark,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs + 2,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.borderDark,
  },
  sidebarAccountName: {
    fontFamily: typography.fontFamily,
    color: '#D4CDC3',
    fontSize: 13,
    fontWeight: '600',
    flex: 1,
  },
  sidebarNav: {
    flex: 1,
    gap: spacing.xs,
  },
  sidebarNavItem: {
    minHeight: 44,
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: spacing.md,
    borderRadius: radius.md,
    position: 'relative',
  },
  sidebarNavActive: {
    backgroundColor: colors.surfaceDark,
  },
  sidebarNavPressed: {
    backgroundColor: '#1E1B18',
  },
  sidebarNavIcon: {
    marginRight: spacing.md,
  },
  sidebarNavText: {
    fontFamily: typography.fontFamily,
    color: '#9E978E',
    fontSize: 14,
    fontWeight: '600',
    flex: 1,
  },
  sidebarNavTextActive: {
    color: colors.white,
    fontWeight: '700',
  },
  sidebarBadge: {
    minWidth: 20,
    height: 20,
    borderRadius: radius.pill,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 5,
  },
  sidebarBadgeText: {
    fontFamily: typography.fontFamily,
    color: colors.white,
    fontSize: 11,
    fontWeight: '800',
  },
  sidebarFooter: {
    paddingTop: spacing.md,
    borderTopWidth: 1,
    borderTopColor: colors.borderDark,
  },
  sidebarFooterText: {
    fontFamily: typography.fontFamily,
    color: '#6E665C',
    fontSize: 11,
    fontWeight: '500',
  },

  // Mobile Header
  mobileHeader: {
    minHeight: 54,
    backgroundColor: colors.backgroundDark,
    paddingHorizontal: spacing.lg,
    paddingBottom: spacing.sm + 2,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderBottomWidth: 1,
    borderBottomColor: colors.borderDark,
  },
  mobileBrand: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  mobileDot: {
    width: 3,
    height: 3,
    borderRadius: 2,
    backgroundColor: colors.primary,
    marginHorizontal: spacing.sm,
  },
  mobileRestaurant: {
    fontFamily: typography.fontFamily,
    color: '#D4CDC3',
    fontSize: 13,
    fontWeight: '600',
  },
  mobileBellBtn: {
    width: 34,
    height: 34,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceDark,
    alignItems: 'center',
    justifyContent: 'center',
  },
  mobileBadge: {
    position: 'absolute',
    top: -2,
    right: -2,
    minWidth: 16,
    height: 16,
    borderRadius: 8,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 3,
  },
  mobileBadgeText: {
    fontFamily: typography.fontFamily,
    color: colors.white,
    fontSize: 9,
    fontWeight: '800',
  },

  // Content Containers (Ample, uncompressed width)
  scroll: {
    flex: 1,
  },
  scrollContainer: {
    flexGrow: 1,
  },
  content: {
    width: '100%',
  },
  contentCompact: {
    paddingHorizontal: spacing.md,
    paddingTop: spacing.md,
  },
  contentWide: {
    width: '100%',
    paddingHorizontal: spacing.xxl,
    paddingTop: spacing.xl,
    paddingBottom: spacing.xxxl,
  },

  // Page Header
  pageHeader: {
    marginBottom: spacing.lg,
    gap: spacing.xs,
  },
  backBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: spacing.xs,
    paddingVertical: spacing.xs,
    paddingHorizontal: spacing.sm,
    marginLeft: -spacing.sm,
    marginBottom: spacing.xs,
    borderRadius: radius.sm,
  },
  backBtnText: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    fontWeight: '600',
    color: colors.ink,
  },
  headerTextWrap: {
    gap: 2,
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  pageTitle: {
    fontFamily: typography.fontFamily,
    color: colors.ink,
    fontSize: 24,
    lineHeight: 30,
    fontWeight: '800',
    letterSpacing: -0.5,
  },
  pageSubtitle: {
    fontFamily: typography.fontFamily,
    color: colors.muted,
    fontSize: 14,
    lineHeight: 20,
  },
  headerRightWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
  },
  pressed: {
    opacity: 0.7,
  },

  // Mobile Bottom Navigation
  bottomNav: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    flexDirection: 'row',
    backgroundColor: colors.backgroundDark,
    borderTopWidth: 1,
    borderTopColor: colors.borderDark,
    paddingTop: spacing.xs + 2,
    paddingHorizontal: spacing.sm,
    ...shadows.md,
  },
  bottomNavItem: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 48,
    gap: 3,
  },
  bottomNavItemPressed: {
    opacity: 0.75,
  },
  bottomIconWrap: {
    width: 36,
    height: 28,
    borderRadius: radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  bottomIconWrapActive: {
    backgroundColor: colors.surfaceDark,
  },
  bottomNavLabel: {
    fontFamily: typography.fontFamily,
    color: '#A39D95',
    fontSize: 11,
    fontWeight: '600',
  },
  bottomNavLabelActive: {
    color: colors.white,
    fontWeight: '700',
  },
  bottomBadge: {
    position: 'absolute',
    top: -3,
    right: -3,
    minWidth: 16,
    height: 16,
    borderRadius: radius.pill,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 3,
  },
  bottomBadgeText: {
    fontFamily: typography.fontFamily,
    color: colors.white,
    fontSize: 9,
    fontWeight: '800',
  },
});
