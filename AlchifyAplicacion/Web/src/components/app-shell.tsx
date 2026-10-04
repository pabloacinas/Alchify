import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import { router, usePathname } from 'expo-router';
import { useEffect, useState } from 'react';
import {
  AppState,
  Image,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
  useWindowDimensions,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { colors, radius, shadows, spacing, typography } from '@/theme/tokens';
import { api } from '@/lib/api';
import { useAuth } from '@/auth/auth-context';

const completeNavItems = [
  { href: '/agenda', label: 'Agenda', icon: 'calendar-month-outline' as const, activeIcon: 'calendar-month' as const },
  { href: '/mesas', label: 'Mesas', icon: 'table-chair' as const, activeIcon: 'table-furniture' as const },
  { href: '/analitica', label: 'Analítica', icon: 'chart-box-outline' as const, activeIcon: 'chart-box' as const },
  { href: '/notificaciones', label: 'Avisos', icon: 'bell-outline' as const, activeIcon: 'bell' as const },
] as const;

const basicNavItems = [
  { href: '/solicitudes', label: 'Solicitudes', icon: 'inbox-arrow-down-outline' as const, activeIcon: 'inbox-arrow-down' as const },
] as const;

function isAccountPath(pathname: string) {
  return pathname === '/cuenta' || pathname === '/mi-plan' || pathname === '/consumo';
}

function isSettingsPath(pathname: string) {
  return pathname.startsWith('/ajustes');
}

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
  refreshing = false,
  onRefresh,
  navigationGuard,
}: {
  children: React.ReactNode;
  title: string;
  subtitle?: string;
  headerRight?: React.ReactNode;
  unread?: number;
  scroll?: boolean;
  backAction?: () => void;
  refreshing?: boolean;
  onRefresh?: () => void;
  navigationGuard?: () => boolean;
}) {
  const { width } = useWindowDimensions();
  const compact = width < 840;
  const insets = useSafeAreaInsets();
  const pathname = usePathname();
  const { restaurant, user } = useAuth();
  const [liveUnread, setLiveUnread] = useState(unread);

  useEffect(() => {
    if (user?.service_mode === 'basic') {
      return;
    }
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
  }, [pathname, user?.service_mode]);

  const displayedUnread = user?.service_mode === 'basic'
    ? 0
    : pathname === '/notificaciones' ? unread : liveUnread;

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
      {!compact ? <Sidebar pathname={pathname} unread={displayedUnread} navigationGuard={navigationGuard} /> : null}

      <View style={styles.main}>
        {/* Mobile Slim Header */}
        {compact ? (
          <View style={[styles.mobileHeader, { paddingTop: Math.max(insets.top, 12) }]}>
            <View style={styles.mobileBrand}>
              <BrandLogo size={26} textVariant="light" />
              <View style={styles.mobileDot} />
              <Text style={styles.mobileRestaurant} numberOfLines={1}>
                {restaurant.location || restaurant.name}
              </Text>
            </View>
            <Pressable
              onPress={() => { if (!navigationGuard || navigationGuard()) router.navigate('/ajustes' as any); }}
              style={styles.mobileSettingsBtn}
              accessibilityRole="link"
              accessibilityLabel="Abrir ajustes"
              accessibilityState={{ selected: isSettingsPath(pathname) }}
            >
              <MaterialCommunityIcons name="cog-outline" size={21} color={colors.primary} />
            </Pressable>
            {user?.service_mode !== 'basic' && pathname !== '/notificaciones' && displayedUnread > 0 ? (
              <Pressable
                onPress={() => { if (!navigationGuard || navigationGuard()) router.navigate('/notificaciones'); }}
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
            refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.primary} /> : undefined}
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
            navigationGuard={navigationGuard}
          />
        ) : null}
      </View>
    </View>
  );
}

// ==========================================
// DESKTOP SIDEBAR
// ==========================================

function Sidebar({ pathname, unread, navigationGuard }: { pathname: string; unread: number; navigationGuard?: () => boolean }) {
  const { user, restaurant } = useAuth();
  const navItems = user?.service_mode === 'integrated' ? [] : user?.service_mode === 'basic' ? basicNavItems : completeNavItems;
  const avatarUri = user?.avatar_base64;
  const accountActive = isAccountPath(pathname);

  return (
    <View style={styles.sidebar}>
      {/* Brand */}
      <View style={styles.sidebarHeader}>
        <BrandLogo size={36} textVariant="light" />
      </View>

      {/* Nav List */}
      <View style={styles.sidebarNav}>
        {navItems.map((item) => {
          const active = pathname === item.href || (item.href === '/agenda' && pathname === '/');
          const count = item.href === '/notificaciones' ? unread : 0;
          return (
            <Pressable
              key={item.href}
              onPress={() => { if (!navigationGuard || navigationGuard()) router.navigate(item.href as any); }}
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

      <Pressable
        onPress={() => { if (!navigationGuard || navigationGuard()) router.navigate('/ajustes' as any); }}
        accessibilityRole="link"
        accessibilityState={{ selected: isSettingsPath(pathname) }}
        style={({ pressed }) => [styles.sidebarNavItem, isSettingsPath(pathname) && styles.sidebarNavActive, pressed && styles.sidebarNavPressed]}
      >
        <MaterialCommunityIcons name="cog-outline" size={22} color={isSettingsPath(pathname) ? colors.primary : colors.muted} style={styles.sidebarNavIcon} />
        <Text style={[styles.sidebarNavText, isSettingsPath(pathname) && styles.sidebarNavTextActive]}>Ajustes</Text>
      </Pressable>

      {/* Sidebar Account / Footer */}
      <View style={styles.sidebarFooter}>
        <Pressable
          onPress={() => { if (!navigationGuard || navigationGuard()) router.navigate('/cuenta'); }}
          accessibilityRole="link"
          accessibilityState={{ selected: accountActive }}
          style={({ pressed }) => [
            styles.sidebarAccountBadge,
            accountActive && styles.sidebarAccountBadgeActive,
            pressed && styles.pressed,
          ]}
        >
          {avatarUri ? (
            <Image
              source={{ uri: avatarUri }}
              style={styles.sidebarAvatar}
            />
          ) : (
            <View style={styles.sidebarAvatarPlaceholder}>
              <Text style={styles.sidebarAvatarInitial}>{user?.username?.charAt(0).toUpperCase() || 'A'}</Text>
            </View>
          )}
          <View style={styles.sidebarAccountInfo}>
            <Text style={styles.sidebarAccountName} numberOfLines={1}>
              {user?.username ? `@${user.username}` : restaurant.name}
            </Text>
            <Text style={styles.sidebarAccountRole} numberOfLines={1}>
              {restaurant.location || 'Cuenta'}
            </Text>
          </View>
        </Pressable>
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
  navigationGuard,
}: {
  pathname: string;
  unread: number;
  bottomInset: number;
  navigationGuard?: () => boolean;
}) {
  const { user } = useAuth();
  const navItems = user?.service_mode === 'integrated' ? [] : user?.service_mode === 'basic' ? basicNavItems : completeNavItems;
  const avatarUri = user?.avatar_base64;
  const accountActive = isAccountPath(pathname);

  return (
    <View
      role="tablist"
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
            onPress={() => { if (!navigationGuard || navigationGuard()) router.navigate(item.href as any); }}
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

      {/* Account Tab on Mobile */}
      <Pressable
        key="/cuenta"
        onPress={() => { if (!navigationGuard || navigationGuard()) router.navigate('/cuenta'); }}
        accessibilityRole="tab"
        accessibilityState={{ selected: accountActive }}
        style={({ pressed }) => [
          styles.bottomNavItem,
          pressed && styles.bottomNavItemPressed,
        ]}
      >
        <View style={[styles.bottomIconWrap, accountActive && styles.bottomIconWrapActive]}>
          {avatarUri ? (
             <Image
               source={{ uri: avatarUri }}
               style={[styles.bottomAvatar, accountActive && styles.bottomAvatarActive]}
             />
          ) : (
            <MaterialCommunityIcons
              name={accountActive ? 'account-circle' : 'account-circle-outline'}
              size={22}
              color={accountActive ? colors.primary : '#A39D95'}
            />
          )}
        </View>
        <Text style={[styles.bottomNavLabel, accountActive && styles.bottomNavLabelActive]}>
          Cuenta
        </Text>
      </Pressable>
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
    padding: spacing.sm,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.borderDark,
    gap: spacing.sm,
  },
  sidebarAccountBadgeActive: {
    backgroundColor: colors.charcoalSoft,
  },
  sidebarAvatar: {
    width: 32,
    height: 32,
    borderRadius: 16,
  },
  sidebarAvatarPlaceholder: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sidebarAvatarInitial: {
    fontFamily: typography.brandFontFamily,
    color: colors.white,
    fontSize: 14,
    fontWeight: '800',
  },
  sidebarAccountInfo: {
    flex: 1,
    gap: 2,
  },
  sidebarAccountName: {
    fontFamily: typography.fontFamily,
    color: '#D4CDC3',
    fontSize: 13,
    fontWeight: '700',
  },
  sidebarAccountRole: {
    fontFamily: typography.fontFamily,
    color: colors.muted,
    fontSize: 11,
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
    flex: 1,
    minWidth: 0,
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
    flexShrink: 1,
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
  mobileSettingsBtn: {
    width: 48,
    height: 48,
    alignItems: 'center',
    justifyContent: 'center',
    marginLeft: spacing.xs,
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
    minHeight: 48,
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
    color: colors.inkSecondary,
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
  bottomAvatar: {
    width: 22,
    height: 22,
    borderRadius: 11,
    opacity: 0.7,
  },
  bottomAvatarActive: {
    opacity: 1,
    borderWidth: 1,
    borderColor: colors.primary,
  },
});
