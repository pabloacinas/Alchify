'use client';

import { useRouter } from 'next/navigation';
import { useState, useTransition } from 'react';
import { duplicatePlanAction } from '@/server/actions';

export function DuplicatePlan({ planId, planName }: { planId: string; planName: string }) {
  const router = useRouter();
  const [name, setName] = useState(`${planName} · copia`);
  const [message, setMessage] = useState('');
  const [pending, startTransition] = useTransition();
  const duplicate = () => {
    if (!name.trim()) { setMessage('Indica un nombre para el duplicado.'); return; }
    if (!window.confirm(`Duplicar «${planName}» como «${name.trim()}»? El nuevo plan empezará sin suscripciones.`)) return;
    const form = new FormData(); form.set('plan_id', planId); form.set('name', name.trim());
    startTransition(async () => { const result = await duplicatePlanAction(form); if (result?.error) setMessage(result.error); else if (result?.id) router.push(`/planes/${result.id}`); });
  };
  return <section className="section"><div className="panel"><div className="section-head"><div><h2>Personalizar sin afectar suscripciones</h2><p>Duplica este catálogo para editarlo de forma independiente.</p></div><span className="badge">Recomendado</span></div><div className="form-footer" style={{ borderTop: 0, marginTop: 0, paddingTop: 0 }}><div className="field" style={{ flex: 1, minWidth: 240 }}><label htmlFor="duplicate-plan-name">Nombre del duplicado</label><input id="duplicate-plan-name" value={name} onChange={(event) => setName(event.target.value)} /></div><button className="button button-quiet" type="button" onClick={duplicate} disabled={pending}>{pending ? 'Duplicando…' : 'Duplicar plan'}</button></div>{message ? <p className="error-text" role="alert">{message}</p> : null}</div></section>;
}
