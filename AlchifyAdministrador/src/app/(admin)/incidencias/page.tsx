import { DeviceDateTime } from '@/components/device-date-time';
import Link from 'next/link';
import { StatusBadge } from '@/components/ui/status-badge';
import { getIncidents, getRestaurants } from '@/server/data';
import { INCIDENT_LABEL } from '@/lib/constants';

export const dynamic = 'force-dynamic';

export default async function IncidenciasPage({ searchParams }: { searchParams: Promise<{ restaurante?: string; tipo?: string; severidad?: string }> }) {
  const sp = await searchParams;
  const incidents = await getIncidents(sp.restaurante, sp.tipo, sp.severidad);
  const restaurants = await getRestaurants();

  const incidentTypes = [
    { value: 'call_error', label: 'Llamada con error' },
    { value: 'call_stuck', label: 'Llamada atascada' },
    { value: 'economics_error', label: 'Error de costes' },
    { value: 'message_dead', label: 'Mensaje fallido' },
    { value: 'message_retry', label: 'Mensaje en reintento' },
    { value: 'push_dead', label: 'Push fallido' },
  ];

  const errors = incidents.filter((i) => i.severity === 'error').length;
  const warnings = incidents.length - errors;

  return (
    <div className="workspace">
      <div className="topbar">
        <div>
          <h1>Incidencias</h1>
          <p className="lede">{incidents.length} eventos ({errors} errores, {warnings} avisos)</p>
        </div>
      </div>

      <form className="filter-bar" method="GET">
        <div className="filter-item">
          <label htmlFor="filter-restaurante">Restaurante</label>
          <select id="filter-restaurante" name="restaurante" defaultValue={sp.restaurante ?? ''}>
            <option value="">Todos</option>
            {restaurants.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </div>
        <div className="filter-item">
          <label htmlFor="filter-tipo">Tipo</label>
          <select id="filter-tipo" name="tipo" defaultValue={sp.tipo ?? ''}>
            <option value="">Todos</option>
            {incidentTypes.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select>
        </div>
        <div className="filter-item">
          <label htmlFor="filter-severidad">Severidad</label>
          <select id="filter-severidad" name="severidad" defaultValue={sp.severidad ?? ''}>
            <option value="">Todas</option>
            <option value="error">Error</option>
            <option value="warning">Aviso</option>
          </select>
        </div>
        <button className="button button-quiet button-small" type="submit">Filtrar</button>
      </form>

      <div className="panel" style={{ padding: 0 }}>
        {incidents.map((inc, i) => (
          <div className="incident-row" key={`${inc.type}-${inc.entity_id}-${i}`}>
            <div className={`incident-severity incident-severity-${inc.severity}`}>
              <StatusBadge variant={inc.severity === 'error' ? 'error' : 'warning'} label={inc.severity === 'error' ? 'Error' : 'Aviso'} />
            </div>
            <div>
              <strong>{INCIDENT_LABEL[inc.type] ?? inc.type}</strong>
              <span className="meta" style={{ display: 'block' }}>{inc.restaurant_name} · <DeviceDateTime value={inc.occurred_at} /></span>
              <span style={{ fontSize: 13, color: 'var(--muted)' }}>{inc.summary}{inc.details ? ` — ${inc.details}` : ''}</span>
            </div>
            <Link href={inc.link_type === 'llamada' ? `/llamadas/${inc.link_id}` : `/restaurantes/${inc.restaurant_id}`} className="button button-quiet button-small">
              Ver
            </Link>
          </div>
        ))}
        {!incidents.length ? <div className="empty">No hay incidencias detectadas.</div> : null}
      </div>
    </div>
  );
}
