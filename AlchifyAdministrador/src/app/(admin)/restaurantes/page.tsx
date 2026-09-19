import Link from 'next/link';
import { Search } from 'lucide-react';
import { getRestaurantListSummary } from '@/server/data';
import { formatMoney } from '@/lib/formatters';

export const dynamic = 'force-dynamic';

export default async function RestaurantesPage({ searchParams }: { searchParams: Promise<{ q?: string; filter?: string }> }) {
  const sp = await searchParams;
  const search = sp.q ?? '';
  const filter = sp.filter ?? '';
  const restaurants = await getRestaurantListSummary();

  const filtered = restaurants.filter((r) => {
    if (search && !r.name.toLowerCase().includes(search.toLowerCase()) && !r.id.toLowerCase().includes(search.toLowerCase())) return false;
    if (filter === 'active' && !r.active) return false;
    if (filter === 'inactive' && r.active) return false;
    if (filter === 'noplan' && r.plan_name) return false;
    return true;
  });

  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Restaurantes</h1><p className="lede">Gestiona las sedes, su configuración y consumo</p></div></div>

      <form className="filter-bar" method="GET">
        <div className="filter-item">
          <label htmlFor="search">Buscar</label>
          <div style={{ position: 'relative' }}>
            <Search size={16} style={{ position: 'absolute', left: 10, top: 10, color: 'var(--muted)' }} />
            <input
              id="search"
              name="q"
              style={{ paddingLeft: 32 }}
              defaultValue={search}
              placeholder="Nombre o ID técnico"
            />
          </div>
        </div>
        <div className="filter-item">
          <label htmlFor="filter-estado">Estado</label>
          <select id="filter-estado" name="filter" defaultValue={filter}>
            <option value="">Todos</option>
            <option value="active">Activos</option>
            <option value="inactive">Inactivos</option>
            <option value="noplan">Sin plan</option>
          </select>
        </div>
        <button className="button button-quiet button-small" type="submit">Filtrar</button>
      </form>

      <div className="rule-table">
        <div className="table-row table-head"><span>Restaurante</span><span>Plan</span><span>Actividad</span><span>Coste mes</span></div>
        {filtered.map((r) => (
          <Link className="table-row" href={`/restaurantes/${r.id}`} key={r.id}>
            <span className="entity">
              <span className="entity-mark">{r.name.slice(0, 1)}</span>
              <span className="entity-copy">
                <strong>{r.name}</strong>
                <span>{r.id} · {r.active ? 'Activo' : 'Inactivo'}</span>
              </span>
            </span>
            <span>{r.plan_name ?? <span className="meta">Sin plan</span>}</span>
            <span>{r.calls_today} llamadas{r.error_count > 0 ? <span className="meta" style={{ color: 'var(--danger)' }}> · {r.error_count} err</span> : ''}</span>
            <span className="price">{formatMoney(r.cost_month)}</span>
          </Link>
        ))}
        {!filtered.length ? <div className="empty">No se encontraron restaurantes con esos filtros.</div> : null}
      </div>
    </div>
  );
}
