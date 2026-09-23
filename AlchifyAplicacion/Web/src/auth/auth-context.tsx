import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { useGlobalSearchParams, usePathname, useRouter } from 'expo-router';
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { AppUser } from '@/types/api';

import { ApiError, api, configureApiRestaurant, setSessionExpiredHandler } from '@/lib/api';
import {
  defaultRestaurant,
  findRestaurant,
  findRestaurantByUsername,
  type RestaurantOption,
} from '@/config/restaurants';

const SELECTED_RESTAURANT_KEY = 'alchify_selected_restaurant';

type AuthValue = {
  user: AppUser | null;
  loading: boolean;
  restaurant: RestaurantOption;
  login: (username: string, password: string) => Promise<AppUser>;
  logout: () => Promise<void>;
  updateUserAvatar: (base64: string | null) => Promise<void>;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AppUser | null>(null);
  const [restaurant, setRestaurant] = useState(defaultRestaurant);
  const [loading, setLoading] = useState(true);
  const pathname = usePathname();
  const searchParams = useGlobalSearchParams<Record<string, string | string[]>>();
  const router = useRouter();

  useEffect(() => {
    let active = true;
    AsyncStorage.getItem(SELECTED_RESTAURANT_KEY)
      .then((savedId) => {
        const selected = findRestaurant(savedId);
        configureApiRestaurant(selected);
        if (active) setRestaurant(selected);
        return api.restore();
      })
      .then((restoredUser) => { if (active) setUser(restoredUser); })
      .catch(() => { if (active) setUser(null); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    // Cuando el token de refresco expira o se invalida, cualquier petición
    // en curso cierra la sesión automáticamente en lugar de mostrar un
    // estado de error sin salida.
    setSessionExpiredHandler(() => setUser(null));
    return () => setSessionExpiredHandler(null);
  }, []);

  useEffect(() => {
    if (loading) return;
    if (!user && pathname !== '/login') {
      const query = new URLSearchParams();
      Object.entries(searchParams).forEach(([key, value]) => {
        if (key !== 'next' && typeof value === 'string') query.set(key, value);
      });
      const suffix = query.toString();
      const next = pathname === '/' ? '/agenda' : `${pathname}${suffix ? `?${suffix}` : ''}`;
      router.replace({ pathname: '/login', params: { next } });
    } else if (user) {
      const basic = user.service_mode === 'basic';
      const integrated = user.service_mode === 'integrated';
      const basicOnly = pathname === '/solicitudes' || pathname === '/solicitud';
      const completeOnly = pathname === '/agenda' || pathname === '/reserva' || pathname === '/mesas' || pathname === '/mesas-configuracion' || pathname === '/notificaciones';
      if (integrated && (pathname === '/' || pathname === '/login' || basicOnly || completeOnly)) {
        router.replace('/cuenta');
      } else if (pathname === '/' || pathname === '/login' || (basic && completeOnly)) {
        router.replace(basic ? '/solicitudes' : '/agenda');
      } else if (!basic && basicOnly) {
        router.replace('/agenda');
      }
    }
  }, [loading, pathname, router, searchParams, user]);

  const value = useMemo<AuthValue>(() => ({
    user,
    loading,
    restaurant,
    async login(username, password) {
      const normalizedUsername = username.trim().toLowerCase();
      const selected = findRestaurantByUsername(normalizedUsername);
      if (!selected) {
        throw new ApiError(401, 'credenciales_invalidas', 'Usuario o contraseña incorrectos.');
      }
      if (selected.id !== restaurant.id) configureApiRestaurant(selected);
      setRestaurant(selected);
      await AsyncStorage.setItem(SELECTED_RESTAURANT_KEY, selected.id);
      const authenticated = await api.login(normalizedUsername, password);
      setUser(authenticated);
      return authenticated;
    },
    async logout() { await api.logout(); setUser(null); },
    async updateUserAvatar(base64) {
      await api.updateAvatar(base64);
      if (user) {
        setUser({ ...user, avatar_base64: base64 });
      }
    }
  }), [loading, restaurant, user]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
