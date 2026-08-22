import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { useGlobalSearchParams, usePathname, useRouter } from 'expo-router';

import { api, setSessionExpiredHandler } from '@/lib/api';

type User = { id: number; username: string; active: boolean; avatar_base64?: string | null };
type AuthValue = {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  updateUserAvatar: (base64: string | null) => Promise<void>;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const pathname = usePathname();
  const searchParams = useGlobalSearchParams<Record<string, string | string[]>>();
  const router = useRouter();

  useEffect(() => {
    api.restore().then(setUser).catch(() => setUser(null)).finally(() => setLoading(false));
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
    } else if (user && (pathname === '/' || pathname === '/login')) {
      router.replace('/agenda');
    }
  }, [loading, pathname, router, searchParams, user]);

  const value = useMemo<AuthValue>(() => ({
    user,
    loading,
    async login(username, password) { setUser(await api.login(username, password)); },
    async logout() { await api.logout(); setUser(null); },
    async updateUserAvatar(base64) {
      await api.updateAvatar(base64);
      if (user) {
        setUser({ ...user, avatar_base64: base64 });
      }
    }
  }), [loading, user]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
