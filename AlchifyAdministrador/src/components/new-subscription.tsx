'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useState, useTransition } from 'react';
import type { Restaurant } from '@/lib/types';
import { saveSubscriptionAction } from '@/server/actions';

export function NewSubscriptionEditor({ planId, restaurants }: { planId: string; restaurants: Restaurant[] }) {
  const router = useRouter();
  const [draft, setDraft] = useState({ display_name: '', starts_on: '', billing_interval_months: 1, active: true, restaurant_ids: [] as string[] });
  const [pending, startTransition] = useTransition();
  const [message, setMessage] = useState('');
  useEffect(() => {
    const timer = setTimeout(() => {
      const now = new Date();
      const day = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
      setDraft((current) => current.starts_on ? current : ({ ...current, starts_on: day }));
    }, 0);
    return () => clearTimeout(timer);
  }, []);
  const toggle = (id: string, checked: boolean) => setDraft((current) => ({ ...current, restaurant_ids: checked ? [...current.restaurant_ids, id] : current.restaurant_ids.filter((item) => item !== id) }));
  const save = () => {
    if (!draft.starts_on) { setMessage('Indica la fecha de alta.'); return; }
    if (!window.confirm(`Crear una suscripción con ${draft.restaurant_ids.length} restaurante(s)?`)) return;
    const form = new FormData(); form.set('payload', JSON.stringify({ plan_id: planId, ...draft }));
    startTransition(async () => { const result = await saveSubscriptionAction(form); if (result?.error) setMessage(result.error); else router.refresh(); });
  };
  return <div className="panel" style={{ marginBottom: 14 }}><div className="section-head"><div><h3>Nueva suscripción o pool</h3><p>Asigna uno o varios restaurantes al mismo plan.</p></div><span className="badge green">Borrador</span></div><div className="form-grid"><div className="field"><label htmlFor="new-sub-name">Nombre visible</label><input id="new-sub-name" value={draft.display_name} onChange={(event) => setDraft({ ...draft, display_name: event.target.value })} placeholder="Suscripción principal" /></div><div className="field"><label htmlFor="new-sub-date">Fecha de alta</label><input id="new-sub-date" type="date" value={draft.starts_on} onChange={(event) => setDraft({ ...draft, starts_on: event.target.value })} /></div><div className="field"><label htmlFor="new-sub-period">Periodicidad</label><select id="new-sub-period" value={draft.billing_interval_months} onChange={(event) => setDraft({ ...draft, billing_interval_months: Number(event.target.value) })}>{[1, 3, 6, 12, 24].map((month) => <option key={month} value={month}>{month} {month === 1 ? 'mes' : 'meses'}</option>)}</select></div><label className="check" style={{ alignSelf: 'end' }}><input type="checkbox" checked={draft.active} onChange={(event) => setDraft({ ...draft, active: event.target.checked })} /> Suscripción activa</label><div className="field full"><span className="field label">Restaurantes del pool</span><div className="grid grid-3">{restaurants.map((restaurant) => <label className="check" key={restaurant.id}><input type="checkbox" checked={draft.restaurant_ids.includes(restaurant.id)} onChange={(event) => toggle(restaurant.id, event.target.checked)} /> {restaurant.name}</label>)}</div></div></div><div className="form-footer"><span className="error-text">{message}</span><button className="button button-primary" type="button" onClick={save} disabled={pending}>{pending ? 'Guardando…' : 'Crear suscripción'}</button></div></div>;
}
