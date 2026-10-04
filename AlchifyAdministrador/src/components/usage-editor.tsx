'use client';

import { useEffect, useState, useTransition } from 'react';
import { DeviceDateTime } from '@/components/device-date-time';
import { BILLING_METER_CODES, BILLING_USAGE_SOURCES } from '@/lib/billing-options';
import type { Restaurant, UsageEvent } from '@/lib/types';
import { deleteUsageEventAction, saveUsageEventAction } from '@/server/actions';

type Option = { id: number; plan_id: string; plan_name: string; display_name: string | null; active: boolean; members: Array<{ id: string; name: string }> };
type Draft = { id?: number; subscription_id: number; restaurant_id: string; meter_code: string; quantity: number; occurred_at: string; source: string; reference: string; details: string; expectedVersion?: string };

const meterLabels: Record<(typeof BILLING_METER_CODES)[number], string> = {
  voice_minutes: 'Minutos de voz',
  sms_messages: 'Mensajes SMS',
  whatsapp_messages: 'Mensajes de WhatsApp',
  whatsapp_chatbot_messages: 'Interacciones del asistente IA',
};

const localDateTime = (iso: string) => {
  const date = new Date(iso);
  if (Number.isNaN(date.valueOf())) return '';
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.valueOf() - offset).toISOString().slice(0, 16);
};
const newDraft = (options: Option[], restaurants: Restaurant[]): Draft => ({
  subscription_id: options[0]?.id ?? 0, restaurant_id: options[0]?.members[0]?.id ?? restaurants[0]?.id ?? '',
  meter_code: 'voice_minutes', quantity: 0, occurred_at: '', source: 'manual', reference: '', details: '{}',
});

export function UsageEditor({ events, options, restaurants }: { events: UsageEvent[]; options: Option[]; restaurants: Restaurant[] }) {
  const [draft, setDraft] = useState<Draft>(() => newDraft(options, restaurants));
  const [editing, setEditing] = useState<number | null>(null);
  const [pending, startTransition] = useTransition();
  const [message, setMessage] = useState('');
  useEffect(() => {
    if (draft.occurred_at) return;
    const timer = setTimeout(() => setDraft((current) => current.occurred_at ? current : ({ ...current, occurred_at: localDateTime(new Date().toISOString()) })), 0);
    return () => clearTimeout(timer);
  }, [draft.occurred_at]);
  const currentOption = options.find((item) => item.id === draft.subscription_id);
  const memberOptions = currentOption?.members ?? restaurants;
  const setField = (field: keyof Draft, value: string | number) => setDraft((current) => ({ ...current, [field]: value }));
  const chooseSubscription = (value: number) => {
    const option = options.find((item) => item.id === value);
    setDraft((current) => ({ ...current, subscription_id: value, restaurant_id: option?.members[0]?.id ?? '' }));
  };
  const edit = (event: UsageEvent) => {
    setEditing(event.id);
    setMessage('');
    setDraft({ id: event.id, subscription_id: event.subscription_id, restaurant_id: event.restaurant_id, meter_code: event.meter_code, quantity: event.quantity, occurred_at: localDateTime(event.occurred_at), source: event.source, reference: event.reference ?? '', details: JSON.stringify(event.details ?? {}, null, 2), expectedVersion: event.updated_at });
  };
  const reset = () => { setEditing(null); setDraft(newDraft(options, restaurants)); setMessage(''); };
  const save = () => {
    let details: unknown;
    try { details = JSON.parse(draft.details || '{}'); } catch { setMessage('Los metadatos deben ser JSON válido.'); return; }
    if (!draft.subscription_id || !draft.restaurant_id || !draft.occurred_at) { setMessage('Completa suscripción, restaurante y fecha.'); return; }
    if (!BILLING_METER_CODES.includes(draft.meter_code as (typeof BILLING_METER_CODES)[number])) { setMessage('Selecciona un contador válido.'); return; }
    if (!BILLING_USAGE_SOURCES.some((source) => source.code === draft.source)) { setMessage('Selecciona un origen válido.'); return; }
    if (!window.confirm(`${editing ? 'Guardar cambios en' : 'Crear'} el evento de consumo?`)) return;
    const form = new FormData();
    form.set('payload', JSON.stringify({ ...draft, occurred_at: new Date(draft.occurred_at).toISOString(), reference: draft.reference || null, details }));
    startTransition(async () => {
      const result = await saveUsageEventAction(form);
      if (result?.error) setMessage(result.error);
      else reset();
    });
  };
  const remove = (event: UsageEvent) => {
    if (!window.confirm('Eliminar este evento del histórico?')) return;
    const form = new FormData();
    form.set('id', String(event.id));
    form.set('expectedVersion', event.updated_at);
    startTransition(async () => {
      const result = await deleteUsageEventAction(form);
      if (result?.error) setMessage(result.error);
    });
  };
  const legacyMeter = !BILLING_METER_CODES.includes(draft.meter_code as (typeof BILLING_METER_CODES)[number]);
  const legacySource = !BILLING_USAGE_SOURCES.some((source) => source.code === draft.source);

  return <>
    <section className="panel">
      <div className="section-head"><div><h2>{editing ? `Editar evento #${editing}` : 'Registrar consumo'}</h2><p>Los eventos son informativos y alimentan la estimación variable del ciclo.</p></div>{editing ? <button type="button" className="button button-quiet button-small" onClick={reset}>Cancelar edición</button> : null}</div>
      <div className="form-grid">
        <div className="field"><label htmlFor="usage-sub">Suscripción</label><select id="usage-sub" value={draft.subscription_id} onChange={(event) => chooseSubscription(Number(event.target.value))}><option value={0}>Selecciona una suscripción</option>{options.map((option) => <option key={option.id} value={option.id}>#{option.id} · {option.plan_name}{option.display_name ? ` · ${option.display_name}` : ''}</option>)}</select></div>
        <div className="field"><label htmlFor="usage-restaurant">Restaurante</label><select id="usage-restaurant" value={draft.restaurant_id} onChange={(event) => setField('restaurant_id', event.target.value)}><option value="">Selecciona un restaurante</option>{memberOptions.map((restaurant) => <option key={restaurant.id} value={restaurant.id}>{restaurant.name}</option>)}</select></div>
        <div className="field"><label htmlFor="usage-meter">Contador</label><select id="usage-meter" value={draft.meter_code} onChange={(event) => setField('meter_code', event.target.value)}>{legacyMeter ? <option value={draft.meter_code}>Contador heredado: {draft.meter_code}</option> : null}{BILLING_METER_CODES.map((meter) => <option key={meter} value={meter}>{meterLabels[meter]}</option>)}</select></div>
        <div className="field"><label htmlFor="usage-quantity">Cantidad</label><input id="usage-quantity" type="number" min="0" step="0.01" value={draft.quantity} onChange={(event) => setField('quantity', Number(event.target.value))} /></div>
        <div className="field"><label htmlFor="usage-occurred">Fecha y hora</label><input id="usage-occurred" type="datetime-local" value={draft.occurred_at} onChange={(event) => setField('occurred_at', event.target.value)} /></div>
        <div className="field"><label htmlFor="usage-source">Origen</label><select id="usage-source" value={draft.source} onChange={(event) => setField('source', event.target.value)}>{legacySource ? <option value={draft.source}>Origen heredado: {draft.source}</option> : null}{BILLING_USAGE_SOURCES.map((source) => <option key={source.code} value={source.code}>{source.label}</option>)}</select></div>
        <div className="field"><label htmlFor="usage-reference">Referencia</label><input id="usage-reference" value={draft.reference} onChange={(event) => setField('reference', event.target.value)} placeholder="Opcional" /></div>
        <div className="field"><label htmlFor="usage-details">Metadatos JSON</label><textarea id="usage-details" value={draft.details} onChange={(event) => setField('details', event.target.value)} /></div>
      </div>
      <div className="form-footer"><span className="error-text" role="alert">{message}</span><button className="button button-primary" type="button" disabled={pending} onClick={save}>{pending ? 'Guardando…' : editing ? 'Guardar evento' : 'Crear evento'}</button></div>
    </section>
    <section className="section"><div className="section-head"><div><h2>Histórico reciente</h2><p>Últimos 500 eventos, ordenados por fecha de consumo.</p></div></div><div className="rule-table"><div className="table-row table-head"><span>Evento</span><span>Suscripción / sede</span><span>Cantidad</span><span>Acciones</span></div>{events.map((event) => <div className="table-row" key={event.id}><span className="entity"><span className="entity-mark" aria-hidden="true">↗</span><span className="entity-copy"><strong>{event.meter_code}</strong><span><DeviceDateTime value={event.occurred_at} /> · {event.source}{event.reference ? ` · ${event.reference}` : ''}</span></span></span><span>{event.restaurant_name}<span className="meta" style={{ display: 'block' }}>Suscripción #{event.subscription_id}</span></span><span className="price">{event.quantity.toLocaleString('es-ES')}</span><span className="actions"><button className="button button-quiet button-small" type="button" onClick={() => edit(event)}>Editar</button><button className="button button-danger button-small" type="button" onClick={() => remove(event)} disabled={pending}>Borrar</button></span></div>)}{!events.length ? <div className="empty">Todavía no hay eventos de consumo.</div> : null}</div></section>
  </>;
}
