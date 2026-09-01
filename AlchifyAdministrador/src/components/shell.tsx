import Link from 'next/link';
import { logoutAction } from '@/server/actions';
import { requireSession } from '@/server/auth';

const links = [
  ['dashboard', 'Resumen', '⌂'], ['planes', 'Planes', '▤'], ['consumo', 'Consumo', '◒'], ['auditoria', 'Auditoría', '≡'], ['cuenta', 'Cuenta', '◉'],
] as const;

export async function AdminShell({ children, title, subtitle, eyebrow = 'Alchify Administrador', active }: { children: React.ReactNode; title: string; subtitle?: string; eyebrow?: string; active: string }) {
  const session = await requireSession();
  return (
    <div className="admin-frame">
      <aside className="rail">
        <Link href="/dashboard" className="wordmark" aria-label="Alchify Administrador">
          ALCHIFY <span>administrador privado</span>
        </Link>
        <nav className="nav" aria-label="Navegación principal">
          {links.map(([href, label, icon]) => <Link key={href} href={`/${href}`} aria-current={active === href ? 'page' : undefined}><span className="nav-icon" aria-hidden="true">{icon}</span>{label}</Link>)}
        </nav>
        <div className="rail-bottom">Sesión: <strong>{session.username}</strong><form action={logoutAction} style={{ marginTop: 10 }}><button className="button button-quiet button-small" type="submit" style={{ color: 'var(--ivory)', borderColor: '#6b6158' }}>Cerrar sesión</button></form></div>
      </aside>
      <main className="main">
        <header className="topbar"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{subtitle ? <p className="lede">{subtitle}</p> : null}</div><div className="badge green">Base de datos conectada</div></header>
        <div className="workspace">{children}</div>
      </main>
    </div>
  );
}
