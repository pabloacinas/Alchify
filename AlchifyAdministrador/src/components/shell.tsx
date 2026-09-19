import Link from 'next/link';
import { LogOut } from 'lucide-react';
import { NavLink } from '@/components/nav-link';
import type { NavIconName } from '@/components/nav-link';
import { logoutAction } from '@/server/actions';
import { requireSession } from '@/server/auth';

type NavItem = { href: string; label: string; icon: NavIconName };

const mainLinks = [
  { href: '/inicio', label: 'Inicio', icon: 'layoutDashboard' },
  { href: '/restaurantes', label: 'Restaurantes', icon: 'store' },
  { href: '/llamadas', label: 'Llamadas', icon: 'phone' },
  { href: '/costes', label: 'Costes', icon: 'dollarSign' },
  { href: '/incidencias', label: 'Incidencias', icon: 'alertTriangle' },
  { href: '/configuracion', label: 'Configuración', icon: 'settings' },
] satisfies readonly NavItem[];

const secondaryLinks = [
  { href: '/pagos', label: 'Pagos', icon: 'creditCard' },
  { href: '/planes', label: 'Planes', icon: 'fileText' },
  { href: '/auditoria', label: 'Auditoría', icon: 'clipboardList' },
  { href: '/cuenta', label: 'Cuenta', icon: 'user' },
] satisfies readonly NavItem[];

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
