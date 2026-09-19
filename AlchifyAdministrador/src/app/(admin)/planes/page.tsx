import Link from 'next/link';
import { PageHeader } from '@/components/ui/page-header';
import { getDashboard } from '@/server/data';

export const dynamic = 'force-dynamic';

const money = (value: number) => new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' }).format(value);

export default async function PlansPage() {
  const { plans } = await getDashboard();
  return (
    <div className="workspace">
      <PageHeader title="Catálogo de planes" subtitle="Nombres, cuotas, límites y extras configurables desde la base de datos." />
      <div className="section" style={{ marginTop: 0 }}>
        <div className="section-head">
          <div><h2>Planes configurados</h2><p>Un plan puede estar asociado a varias suscripciones o pools.</p></div>
          <Link className="button button-primary" href="/planes/nuevo">Crear plan</Link>
        </div>
        <div className="rule-table">
          <div className="table-row table-head"><span>Plan</span><span>Suscripciones</span><span>Cuota fija</span><span>Estado</span></div>
          {plans.map((plan) => (
            <Link className="table-row" href={`/planes/${plan.id}`} key={plan.id}>
              <span className="entity">
                <span className="entity-mark">{plan.name.slice(0, 1)}</span>
                <span className="entity-copy"><strong>{plan.name}</strong><span>{plan.id}</span></span>
              </span>
              <span>{plan.subscription_count} suscripciones · {plan.restaurant_count} restaurantes</span>
              <span className="price">{money(plan.monthly_fixed)} / mes</span>
              <span className={`status ${plan.active ? '' : 'off'}`}>{plan.active ? 'Activo' : 'Inactivo'}</span>
            </Link>
          ))}
          {!plans.length ? <div className="empty">Todavía no hay planes.</div> : null}
        </div>
      </div>
    </div>
  );
}
