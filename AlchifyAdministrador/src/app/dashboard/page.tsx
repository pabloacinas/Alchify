import Link from 'next/link';
import { AdminShell } from '@/components/shell';
import { requireSession } from '@/server/auth';
import { getDashboard } from '@/server/data';

export const dynamic = 'force-dynamic';

const money = (value: number) => new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' }).format(value);

export default async function DashboardPage() {
  await requireSession();
  const data = await getDashboard();
  return <AdminShell active="dashboard" title="Resumen operativo" subtitle="La lectura rápida de planes, restaurantes y coste mostrado en este momento.">
    <section className="grid grid-4" aria-label="Indicadores generales">
      <div className="stat"><span className="meta">Restaurantes</span><strong>{data.totals.restaurants}</strong><small>en el inventario</small></div>
      <div className="stat"><span className="meta">Planes activos</span><strong>{data.totals.activePlans}</strong><small>catálogo vigente</small></div>
      <div className="stat"><span className="meta">Cuota catalogada</span><strong>{money(data.totals.monthlyFixed)}</strong><small>suma de planes activos</small></div>
      <div className="stat"><span className="meta">Eventos de consumo</span><strong>{data.totals.usageEvents}</strong><small>histórico registrado</small></div>
    </section>
    <section className="section"><div className="section-head"><div><h2>Restaurantes</h2><p>Qué suscripción ve cada sede y cuál es su coste fijo.</p></div><Link className="button button-primary" href="/planes/nuevo">Crear plan</Link></div>
      <div className="rule-table"><div className="table-row table-head"><span>Restaurante</span><span>Plan actual</span><span>Cuota mensual</span><span>Estado</span></div>
        {data.restaurants.map((restaurant) => <Link className="table-row" href={restaurant.plan_id ? `/planes/${restaurant.plan_id}` : '/planes/nuevo'} key={restaurant.id}><span className="entity"><span className="entity-mark" aria-hidden="true">{restaurant.name.slice(0, 1)}</span><span className="entity-copy"><strong>{restaurant.name}</strong><span>{restaurant.id}</span></span></span><span>{restaurant.plan_name ?? <span className="meta">Sin plan activo</span>}</span><span className="price">{restaurant.plan_id ? money(restaurant.fixed_monthly) : '—'}</span><span className={`status ${restaurant.plan_id ? '' : 'off'}`}>{restaurant.plan_id ? 'Activo' : 'Pendiente'}</span></Link>)}
        {!data.restaurants.length ? <div className="empty">No hay restaurantes en la base de datos.</div> : null}
      </div>
    </section>
    <section className="section"><div className="section-head"><div><h2>Catálogo de planes</h2><p>Edita el acuerdo comercial desde su ficha.</p></div><Link className="button button-quiet" href="/planes">Ver todos</Link></div>
      <div className="grid grid-3">{data.plans.slice(0, 6).map((plan) => <Link className="panel" href={`/planes/${plan.id}`} key={plan.id}><div className="section-head" style={{ marginBottom: 8 }}><h3>{plan.name}</h3><span className={`badge ${plan.active ? 'green' : 'gray'}`}>{plan.active ? 'Activo' : 'Inactivo'}</span></div><p className="meta">{plan.id}</p><p className="price" style={{ margin: '16px 0 0' }}>{money(plan.monthly_fixed)} <span className="meta">/ mes</span></p><p className="meta">{plan.subscription_count} suscripciones · {plan.restaurant_count} restaurantes</p></Link>)}</div>
    </section>
  </AdminShell>;
}
