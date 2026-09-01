'use client';

import { useRouter } from 'next/navigation';
import { useState, useTransition } from 'react';
import { deletePlanAction } from '@/server/actions';

export function PlanDangerZone({ planId, planName }: { planId: string; planName: string }) {
  const router = useRouter();
  const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState('');
  const [pending, startTransition] = useTransition();
  const remove = () => {
    if (confirmation !== planName) { setError('Escribe exactamente el nombre del plan para confirmar.'); return; }
    if (!window.confirm(`Esta acción eliminará «${planName}», sus suscripciones y todo su consumo histórico. ¿Continuar?`)) return;
    const form = new FormData(); form.set('plan_id', planId); form.set('confirmation', confirmation);
    startTransition(async () => { const result = await deletePlanAction(form); if (result?.error) setError(result.error); else router.push('/planes'); });
  };
  return <section className="section"><div className="panel" style={{ borderColor: '#e9b8b2' }}><h2>Zona de peligro</h2><p className="lede" style={{ marginTop: 7 }}>El borrado físico elimina las suscripciones, membresías y eventos de consumo asociados. La auditoría conservará un snapshot de lo eliminado.</p><div className="form-grid" style={{ marginTop: 18 }}><div className="field"><label htmlFor="delete-plan-confirm">Escribe el nombre del plan para confirmar</label><input id="delete-plan-confirm" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} placeholder={planName} /></div><div className="actions" style={{ alignItems: 'end' }}><button className="button button-danger" type="button" onClick={remove} disabled={pending}>{pending ? 'Eliminando…' : 'Eliminar plan físicamente'}</button></div></div>{error ? <p className="error-text" role="alert" style={{ marginBottom: 0 }}>{error}</p> : null}</div></section>;
}
