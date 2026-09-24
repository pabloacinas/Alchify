import { getCostOverview, getRestaurants } from '@/server/data';
import { formatMoney, formatNumber } from '@/lib/formatters';

export const dynamic = 'force-dynamic';

function dateDaysAgo(days: number) {
  const date = new Date();
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
}

export default async function CostesPage({ searchParams }: { searchParams: Promise<{ restaurant?: string; since?: string }> }) {
  const sp = await searchParams;
  const restaurant = sp.restaurant;
  const overview = await getCostOverview(restaurant, sp.since);
  const restaurants = await getRestaurants();
  const totalCalls = Number(overview.total?.total_calls ?? 0);
  const actualVoiceCalls = Number(overview.total?.actual_voice_calls ?? 0);
  const provisionalVoiceCalls = Number(overview.total?.provisional_voice_calls ?? 0);
  const pendingVoiceCalls = Math.max(totalCalls - actualVoiceCalls - provisionalVoiceCalls, 0);
  const totalCost = Number(overview.total?.total_cost ?? 0);
  const hasAnyVoiceCost = actualVoiceCalls + provisionalVoiceCalls > 0;

  return (
    <div className="workspace">
      <div className="topbar"><div><h1>Costes</h1><p className="lede">Desglose económico de llamadas y servicios</p></div></div>

      <div className="grid grid-4" style={{ marginBottom: 24 }}>
        <div className="stat"><span className="meta">{pendingVoiceCalls > 0 ? 'Coste instrumentado' : 'Coste total'}</span><strong>{hasAnyVoiceCost || totalCalls === 0 ? formatMoney(totalCost) : '—'}</strong></div>
        <div className="stat"><span className="meta">Llamadas</span><strong>{totalCalls}</strong></div>
        <div className="stat"><span className="meta">Coste medio/llamada</span><strong>{formatMoney(Number(overview.total?.avg_cost_per_call ?? 0))}</strong></div>
        <div className="stat"><span className="meta">Coste medio/minuto</span><strong>{formatMoney(Number(overview.total?.avg_cost_per_minute ?? 0))}</strong></div>
      </div>

      {totalCalls > 0 ? <div className={`notice ${pendingVoiceCalls > 0 || provisionalVoiceCalls > 0 ? 'warning' : 'success'}`} style={{ marginBottom: 24 }}>
        Twilio voz: {actualVoiceCalls} con precio real, {provisionalVoiceCalls} con cálculo provisional y {pendingVoiceCalls} pendiente(s).
      </div> : null}

      <form className="filter-bar" method="GET">
        <div className="filter-item">
          <label htmlFor="filter-restaurant">Restaurante</label>
          <select id="filter-restaurant" name="restaurant" defaultValue={restaurant ?? ''}>
            <option value="">Todos</option>
            {restaurants.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </div>
        <div className="filter-item">
          <label htmlFor="filter-since">Periodo</label>
          <select id="filter-since" name="since" defaultValue={sp.since ?? ''}>
            <option value="">Últimos 30 días</option>
            <option value={dateDaysAgo(7)}>Última semana</option>
            <option value={dateDaysAgo(90)}>Últimos 3 meses</option>
            <option value={dateDaysAgo(365)}>Último año</option>
          </select>
        </div>
        <button className="button button-quiet button-small" type="submit">Filtrar</button>
      </form>

      <section className="section">
        <div className="section-head"><div><h2>Por restaurante</h2></div></div>
        <div className="rule-table">
          <div className="table-row table-head table-row-6">
            <span>Restaurante</span><span>Llamadas</span><span>Minutos</span><span>Coste</span><span>€/llamada</span><span>€/min</span>
          </div>
          {overview.byRestaurant.map((r) => (
            <div className="table-row table-row-6" key={r.id}>
              <span>{r.name}</span>
              <span>{r.calls}</span>
              <span>{formatNumber(r.minutes, 0)}</span>
              <span className="price">{r.actual_voice_calls + r.provisional_voice_calls > 0 || r.calls === 0 ? formatMoney(r.cost) : '—'}</span>
              <span>{formatMoney(r.cost_per_call)}</span>
              <span>{formatMoney(r.cost_per_minute)}</span>
            </div>
          ))}
          {!overview.byRestaurant.length ? <div className="empty">No hay datos de costes en este periodo.</div> : null}
        </div>
      </section>

      {overview.byService.length > 0 && (
        <section className="section">
          <div className="section-head"><div><h2>Desglose por proveedor</h2></div></div>
          <div className="rule-table">
            <div className="table-row table-head table-row-4">
              <span>Proveedor</span><span>Servicio</span><span>Componentes</span><span>Total</span>
            </div>
            {overview.byService.map((s, i) => (
              <div className="table-row table-row-4" key={`${s.provider}-${s.service}-${i}`}>
                <span>{s.provider}</span>
                <span>{s.service}</span>
                <span>{s.components}</span>
                <span className="price">{formatMoney(s.total)}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      <p className="meta" style={{ fontStyle: 'italic', marginTop: 16 }}>
        Costes actualmente instrumentados por Alchify. Pueden existir costes adicionales (Cloud Run, Cloud Storage, etc.) no reflejados aquí.
      </p>
    </div>
  );
}
