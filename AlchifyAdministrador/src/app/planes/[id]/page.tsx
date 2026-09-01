import Link from 'next/link';
import { notFound } from 'next/navigation';
import { AdminShell } from '@/components/shell';
import { PlanEditor } from '@/components/plan-editor';
import { PlanDangerZone } from '@/components/plan-danger-zone';
import { SubscriptionEditor } from '@/components/subscription-editor';
import { NewSubscriptionEditor } from '@/components/new-subscription';
import { DuplicatePlan } from '@/components/duplicate-plan';
import { requireSession } from '@/server/auth';
import { getPlanDetail, getRestaurants } from '@/server/data';

export const dynamic = 'force-dynamic';

export default async function PlanPage({ params }: { params: Promise<{ id: string }> }) {
  await requireSession();
  const { id } = await params;
  if (id === 'nuevo') return <AdminShell active="planes" title="Crear un plan" subtitle="Define el acuerdo que después podrás asignar a uno o varios restaurantes."><PlanEditor isNew /><div style={{ marginTop: 25 }}><Link href="/planes" className="button button-quiet">Volver al catálogo</Link></div></AdminShell>;
  const [plan, restaurants] = await Promise.all([getPlanDetail(id), getRestaurants()]);
  if (!plan) notFound();
  return <AdminShell active="planes" title={plan.name} subtitle={`${plan.subscription_count} suscripciones · ${plan.restaurant_count} restaurantes afectados`}><PlanEditor initial={plan} /><DuplicatePlan planId={plan.id} planName={plan.name} /><section className="section"><div className="section-head"><div><h2>Suscripciones y pools</h2><p>La misma configuración puede mostrarse a una sede o compartirse entre varias.</p></div></div><NewSubscriptionEditor planId={plan.id} restaurants={restaurants} />{plan.subscriptions.map((subscription) => <SubscriptionEditor key={subscription.id} subscription={subscription} planId={plan.id} restaurants={restaurants} />)}{!plan.subscriptions.length ? <div className="notice">Este plan aún no tiene una suscripción activa. Usa el formulario anterior para asignarlo.</div> : null}</section><PlanDangerZone planId={plan.id} planName={plan.name} /></AdminShell>;
}
