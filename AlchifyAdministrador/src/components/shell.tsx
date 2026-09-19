import Link from 'next/link';
import {
  LayoutDashboard, Store, Phone, DollarSign, AlertTriangle, Settings,
  CreditCard, FileText, ClipboardList, User, LogOut,
} from 'lucide-react';
import { NavLink } from '@/components/nav-link';
import { logoutAction } from '@/server/actions';
import { requireSession } from '@/server/auth';

const mainLinks = [
  { href: '/inicio', label: 'Inicio', icon: LayoutDashboard },
  { href: '/restaurantes', label: 'Restaurantes', icon: Store },
  { href: '/llamadas', label: 'Llamadas', icon: Phone },
  { href: '/costes', label: 'Costes', icon: DollarSign },
  { href: '/incidencias', label: 'Incidencias', icon: AlertTriangle },
  { href: '/configuracion', label: 'Configuración', icon: Settings },
] as const;

const secondaryLinks = [
  { href: '/pagos', label: 'Pagos', icon: CreditCard },
  { href: '/planes', label: 'Planes', icon: FileText },
  { href: '/auditoria', label: 'Auditoría', icon: ClipboardList },
  { href: '/cuenta', label: 'Cuenta', icon: User },
] as const;

export async function AdminShell({ children }: { children: React.ReactNode }) {
  const session = await requireSession();
  return (
    <div className="admin-frame">
      <aside className="rail">
        <Link href="/inicio" className="wordmark" aria-label="Alchify Administrador">
          ALCHIFY <span>admin</span>
        </Link>
        <nav className="nav nav-main" aria-label="Navegación principal">
          {mainLinks.map((link) => <NavLink key={link.href} {...link} />)}
        </nav>
        <nav className="nav nav-secondary" aria-label="Navegación secundaria">
          {secondaryLinks.map((link) => <NavLink key={link.href} {...link} />)}
        </nav>
        <div className="rail-bottom">
          <span className="rail-user">{session.username}</span>
          <form action={logoutAction}>
            <button className="button button-quiet button-small button-logout" type="submit">
              <LogOut size={14} /> Cerrar sesión
            </button>
          </form>
        </div>
      </aside>
      <main className="main">
        {children}
      </main>
    </div>
  );
}
