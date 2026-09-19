import Link from 'next/link';
import { getCallsList, getRestaurants } from '@/server/data';
import { formatMoney, formatDateTime, formatDuration } from '@/lib/formatters';
import { CALL_STATUS_OPTIONS, CALL_STATUS } from '@/lib/constants';
import { StatusBadge } from '@/components/ui/status-badge';

export const dynamic = 'force-dynamic';

const severityForEstado = (estado: string) => {
  if (estado === 'error') return 'error' as const;
  if (estado === 'en_curso') return 'warning' as const;
  return 'info' as const;
};

export default async function LlamadasPage({ searchParams }: { searchParams: Promise<{ restaurant?: string; estado?: string; offset?: string }> }) {
  const sp = await searchParams;
  const restaurant = sp.restaurant;
  const estado = sp.estado;
  const offset = Number(sp.offset ?? 0);

  const [restaurants, { calls, total }] = await Promise.all([
    getRestaurants(),
    getCallsList(restaurant, estado, offset),
  ]);

  const pageSize = 100;
  const totalPages = Math.ceil(total / pageSize);
  const currentPage = Math.floor(offset / pageSize) + 1;

  const paramBuilder = (updates: Record<string, string | undefined>) => {
    const p = new URLSearchParams();
    const val = (v: string | undefined) => v ?? '';
    if (updates.restaurant !== undefined) p.set('restaurant', val(updates.restaurant));
    else if (restaurant) p.set('restaurant', restaurant);
    if (updates.estado !== undefined) p.set('estado', val(updates.estado));
    else if (estado) p.set('estado', estado);
    if (updates.offset !== undefined) p.set('offset', val(updates.offset));
    return p.toString();
  };

  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Llamadas</h1><p className="lede">{total} registros · Página {currentPage}/{Math.max(totalPages, 1)}</p></div></div>

      <form className="filter-bar" method="GET">
        <div className="filter-item">
          <label htmlFor="filter-restaurant">Restaurante</label>
          <select id="filter-restaurant" name="restaurant" defaultValue={restaurant ?? ''} onChange={(e) => { const p = paramBuilder({ restaurant: e.target.value, offset: '' }); window.location.href = `/llamadas?${p}`; }}>
            <option value="">Todos</option>
            {restaurants.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </div>
        <div className="filter-item">
          <label htmlFor="filter-estado">Estado</label>
          <select id="filter-estado" name="estado" defaultValue={estado ?? ''} onChange={(e) => { const p = paramBuilder({ estado: e.target.value, offset: '' }); window.location.href = `/llamadas?${p}`; }}>
            <option value="">Todos</option>
            {CALL_STATUS_OPTIONS.map((opt) => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
          </select>
        </div>
      </form>

      <div className="rule-table">
        <div className="table-row table-head table-row-6">
          <span>Fecha</span><span>Restaurante</span><span>Teléfono</span><span>Estado</span><span>Duración</span><span>Coste</span>
        </div>
        {calls.map((call) => (
          <Link className="table-row table-row-6" href={`/llamadas/${call.id}`} key={call.id}>
            <span>{formatDateTime(call.iniciada_en)}</span>
            <span>{call.restaurant_name}</span>
            <span style={{ fontFamily: 'var(--mono)', fontSize: 13 }}>{call.telefono}</span>
            <span><StatusBadge variant={severityForEstado(call.estado)} label={CALL_STATUS[call.estado] ?? call.estado} /></span>
            <span>{call.duracion_s != null ? formatDuration(call.duracion_s) : '—'}</span>
            <span className="price">{call.total_call_cost > 0 ? formatMoney(call.total_call_cost) : '—'}</span>
          </Link>
        ))}
        {!calls.length ? <div className="empty">No hay llamadas con esos filtros.</div> : null}
      </div>

      {totalPages > 1 && (
        <div className="pagination">
          {offset > 0 && (
            <a className="button button-quiet button-small" href={`/llamadas?${paramBuilder({ offset: String(offset - pageSize) })}`}>← Anterior</a>
          )}
          <span className="meta" style={{ display: 'flex', alignItems: 'center', padding: '0 12px' }}>Página {currentPage} de {totalPages}</span>
          {offset + pageSize < total && (
            <a className="button button-quiet button-small" href={`/llamadas?${paramBuilder({ offset: String(offset + pageSize) })}`}>Siguiente →</a>
          )}
        </div>
      )}
    </div>
  );
}
