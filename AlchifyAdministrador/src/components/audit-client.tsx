'use client';

import { DeviceDateTime } from '@/components/device-date-time';

import { useState } from 'react';
import type { AuditEntry } from '@/lib/types';

function formatJson(obj: unknown): string {
  return JSON.stringify(obj, null, 2);
}

export function AuditClient({ entries }: { entries: AuditEntry[] }) {
  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Auditoría administrativa</h1><p className="lede">Registro inmutable de cambios, accesos y borrados en cascada.</p></div></div>
      <div className="notice" style={{ marginBottom: 22 }}>Se muestran las últimas 250 operaciones. Haz clic en una fila para ver el detalle completo.</div>
      <section className="panel">
        <div className="audit-row" style={{ borderTop: 0, paddingTop: 0, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '.08em', fontWeight: 800, fontSize: 10 }}>
          <span>Fecha / usuario</span><span>Acción</span><span>Antes → después</span><span>Entidad</span>
        </div>
        {entries.map((entry) => <AuditRow key={entry.id} entry={entry} />)}
        {!entries.length ? <div className="empty">No hay operaciones auditadas.</div> : null}
      </section>
    </div>
  );
}

function AuditRow({ entry }: { entry: AuditEntry }) {
  const [expanded, setExpanded] = useState(false);
  const hasDetail = entry.before_snapshot != null || entry.after_snapshot != null || Object.keys(entry.metadata).length > 0 || entry.batch_id;

  return (
    <>
      <div
        className={`audit-row ${hasDetail ? 'audit-row-expand' : ''}`}
        onClick={() => hasDetail && setExpanded(!expanded)}
        role="button"
        tabIndex={hasDetail ? 0 : undefined}
        onKeyDown={(e) => { if (e.key === 'Enter' && hasDetail) setExpanded(!expanded); }}
      >
        <span>
          <strong><DeviceDateTime value={entry.created_at} /></strong>
          <span className="meta" style={{ display: 'block' }}>{entry.username_snapshot}</span>
        </span>
        <span>
          <strong>{entry.action}</strong>
          {entry.batch_id ? <span className="meta" style={{ display: 'block' }}>Lote {entry.batch_id.slice(0, 8)}</span> : null}
        </span>
        <span className="audit-json" style={expanded ? { maxHeight: 'none' } : undefined}>
          {entry.before_snapshot != null ? <><span style={{ color: 'var(--danger)' }}>Antes:</span> {JSON.stringify(entry.before_snapshot)}</> : '—'}
          <br />↓<br />
          {entry.after_snapshot != null ? <><span style={{ color: 'var(--success)' }}>Después:</span> {JSON.stringify(entry.after_snapshot)}</> : '—'}
        </span>
        <span>
          {entry.entity_type}
          <span className="meta" style={{ display: 'block' }}>{entry.entity_id ?? '—'}</span>
          {entry.restaurant_id ? <span className="meta" style={{ display: 'block' }}>Rest: {entry.restaurant_id}</span> : null}
        </span>
      </div>
      {expanded && (
        <div className="audit-detail" style={{ marginLeft: 40 }}>
          {entry.before_snapshot != null && (
            <div style={{ marginBottom: 12 }}>
              <strong style={{ fontSize: 12, color: 'var(--danger)' }}>Antes</strong>
              <pre className="audit-json" style={{ maxHeight: 300, marginTop: 4, background: 'var(--paper)', padding: 8, borderRadius: 4 }}>{formatJson(entry.before_snapshot)}</pre>
            </div>
          )}
          {entry.after_snapshot != null && (
            <div style={{ marginBottom: 12 }}>
              <strong style={{ fontSize: 12, color: 'var(--success)' }}>Después</strong>
              <pre className="audit-json" style={{ maxHeight: 300, marginTop: 4, background: 'var(--paper)', padding: 8, borderRadius: 4 }}>{formatJson(entry.after_snapshot)}</pre>
            </div>
          )}
          {entry.batch_id && (
            <div style={{ marginBottom: 8 }}>
              <strong style={{ fontSize: 12 }}>Batch ID</strong>
              <span className="meta" style={{ display: 'block', fontFamily: 'var(--mono)', fontSize: 12 }}>{entry.batch_id}</span>
            </div>
          )}
          {Object.keys(entry.metadata).length > 0 && (
            <div>
              <strong style={{ fontSize: 12 }}>Metadata</strong>
              <pre className="audit-json" style={{ maxHeight: 200, marginTop: 4, background: 'var(--paper)', padding: 8, borderRadius: 4 }}>{formatJson(entry.metadata)}</pre>
            </div>
          )}
        </div>
      )}
    </>
  );
}
