import { StatusBadge } from '@/components/ui/status-badge';

export const dynamic = 'force-dynamic';

const json = (value: unknown) => value == null ? '—' : JSON.stringify(value);

export default async function AuditPage() {
  const entries = await import('@/server/data').then((m) => m.getAuditLog());
  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Auditoría administrativa</h1><p className="lede">Registro inmutable de cambios, accesos y borrados en cascada.</p></div></div>
      <div className="notice" style={{ marginBottom: 22 }}>Se muestran las últimas 250 operaciones. Los lotes enlazan las eliminaciones derivadas de un borrado físico.</div>
      <section className="panel">
        <div className="audit-row" style={{ borderTop: 0, paddingTop: 0, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '.08em', fontWeight: 800, fontSize: 10 }}>
          <span>Fecha / usuario</span><span>Acción</span><span>Antes → después</span><span>Entidad</span>
        </div>
        {entries.map((entry) => (
          <div className="audit-row" key={entry.id}>
            <span>
              <strong>{new Intl.DateTimeFormat('es-ES', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(entry.created_at))}</strong>
              <span className="meta" style={{ display: 'block' }}>{entry.username_snapshot}</span>
            </span>
            <span>
              <strong>{entry.action}</strong>
              <span className="meta" style={{ display: 'block' }}>{entry.batch_id ? `Lote ${entry.batch_id.slice(0, 8)}` : 'Operación individual'}</span>
            </span>
            <span className="audit-json">{json(entry.before_snapshot)}<br />↓<br />{json(entry.after_snapshot)}</span>
            <span>{entry.entity_type}<span className="meta" style={{ display: 'block' }}>{entry.entity_id ?? '—'}</span></span>
          </div>
        ))}
        {!entries.length ? <div className="empty">No hay operaciones auditadas.</div> : null}
      </section>
    </div>
  );
}
