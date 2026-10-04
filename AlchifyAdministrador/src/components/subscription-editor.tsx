'use client';

import { useState, useTransition } from 'react';
import type { Restaurant, Subscription } from '@/lib/types';
import { saveSubscriptionAction } from '@/server/actions';
import Link from 'next/link';
import { CancellationButtons } from './payment-controls';

export function SubscriptionEditor({ subscription, planId, restaurants }: { subscription: Subscription; planId: string; restaurants: Restaurant[] }) {
  const [draft, setDraft] = useState({ display_name: subscription.display_name ?? '', starts_on: subscription.starts_on, billing_interval_months: subscription.billing_interval_months, active: subscription.active, restaurant_ids: subscription.members.map((member) => member.id), expectedVersion: subscription.updated_at });
  const [pending, startTransition] = useTransition();
  const [message, setMessage] = useState('');
  if (subscription.payment_provider === 'stripe' || subscription.cancellation_effective_at) return <div className="panel" style={{marginBottom:14}}>
    <h3>Suscripción #{subscription.id} · {subscription.display_name || 'Contratación'}</h3>
    <p>{subscription.payment_provider === 'stripe' ? 'Condiciones pactadas conservadas. Gestiona cobros, enlaces e impuestos en Pagos.' : 'Esta contratación tiene una baja programada o efectiva.'}</p>
    <Link className="button" href="/pagos">Gestionar en Pagos</Link>
    {subscription.payment_provider !== 'stripe' && subscription.active && <CancellationButtons id={subscription.id} scheduled/>}
  </div>;
  const save = () => {
    if (!window.confirm(`Guardar la suscripción #${subscription.id} con ${draft.restaurant_ids.length} restaurante(s)?`)) return;
    const form = new FormData(); form.set('payload', JSON.stringify({ id: subscription.id, plan_id: planId, ...draft }));
    startTransition(async () => { const result = await saveSubscriptionAction(form); if (result?.error) setMessage(result.error); else if (result?.updatedAt) { setDraft((current) => ({ ...current, expectedVersion: result.updatedAt })); setMessage('Suscripción guardada.'); } });
  };
  return <div className="panel" style={{ marginBottom: 14 }}><div className="section-head"><div><h3>Suscripción #{subscription.id}</h3><p>Esta suscripción incluye {subscription.members.length} restaurante(s).</p></div><span className={`badge ${draft.active ? 'green' : 'gray'}`}>{draft.active ? 'Activa' : 'Inactiva'}</span></div><div className="form-grid"><div className="field"><label htmlFor={`sub-name-${subscription.id}`}>Nombre visible</label><input id={`sub-name-${subscription.id}`} value={draft.display_name} onChange={(event) => setDraft({ ...draft, display_name: event.target.value })} /></div><div className="field"><label htmlFor={`sub-date-${subscription.id}`}>Fecha de alta</label><input id={`sub-date-${subscription.id}`} type="date" value={draft.starts_on} onChange={(event) => setDraft({ ...draft, starts_on: event.target.value })} /></div><div className="field"><label htmlFor={`sub-period-${subscription.id}`}>Periodicidad</label><select id={`sub-period-${subscription.id}`} value={draft.billing_interval_months} onChange={(event) => setDraft({ ...draft, billing_interval_months: Number(event.target.value) })}>{[1, 3, 6, 12, 24].map((month) => <option key={month} value={month}>{month} {month === 1 ? 'mes' : 'meses'}</option>)}</select></div><label className="check" style={{ alignSelf: 'end' }}><input type="checkbox" checked={draft.active} onChange={(event) => setDraft({ ...draft, active: event.target.checked })} /> Suscripción activa</label><div className="field full"><span className="field label">Restaurantes del pool</span><div className="grid grid-3">{restaurants.map((restaurant) => <label className="check" key={restaurant.id}><input type="checkbox" checked={draft.restaurant_ids.includes(restaurant.id)} onChange={(event) => setDraft({ ...draft, restaurant_ids: event.target.checked ? [...draft.restaurant_ids, restaurant.id] : draft.restaurant_ids.filter((id) => id !== restaurant.id) })} /> {restaurant.name}</label>)}</div><span className="helper">Un restaurante solo puede pertenecer a una suscripción activa; al guardar se moverá si estaba en otra.</span></div></div><div className="form-footer"><span className={message === 'Suscripción guardada.' ? 'badge green' : 'error-text'} role="status">{message}</span><button className="button button-primary" type="button" onClick={save} disabled={pending}>{pending ? 'Guardando…' : 'Guardar suscripción'}</button></div></div>;
}
