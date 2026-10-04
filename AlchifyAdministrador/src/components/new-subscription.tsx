'use client';
import { useRouter } from 'next/navigation';
import { useEffect, useState, useTransition } from 'react';
import type { Restaurant } from '@/lib/types';
import { saveSubscriptionAction } from '@/server/actions';

export function NewSubscriptionEditor({planId,restaurants}:{planId:string;restaurants:Restaurant[]}) {
  const router=useRouter();
  const [draft,setDraft]=useState({display_name:'',starts_on:'',billing_interval_months:1,active:true,restaurant_ids:[] as string[],payment_provider:'stripe',payer_email:'',stripe_tax_enabled:false});
  const [pending,startTransition]=useTransition();
  const [message,setMessage]=useState('');
  useEffect(()=>{const timer=setTimeout(()=>setDraft(current=>({...current,starts_on:new Date().toLocaleDateString('sv-SE')})),0);return ()=>clearTimeout(timer);},[]);
  const save=()=>{
    if (!draft.starts_on || !draft.restaurant_ids.length) {setMessage('Indica una fecha y al menos un restaurante.');return;}
    if (!window.confirm(draft.payment_provider==='stripe'?'Crear la contratación pendiente de pago con estas condiciones?':'Crear la suscripción local?')) return;
    const form=new FormData();form.set('payload',JSON.stringify({plan_id:planId,...draft}));
    startTransition(async()=>{const result=await saveSubscriptionAction(form);if(result?.error)setMessage(result.error);else {router.push('/pagos');router.refresh();}});
  };
  return <div className="panel" style={{marginBottom:14}}>
    <div className="section-head"><div><h3>Nueva suscripción o pool</h3><p>Define el acuerdo y después genera el enlace desde Pagos.</p></div><span className="badge">Borrador</span></div>
    <div className="form-grid">
      <div className="field"><label htmlFor="new-sub-mode">Cobro</label><select id="new-sub-mode" value={draft.payment_provider} onChange={event=>setDraft({...draft,payment_provider:event.target.value})}><option value="stripe">Stripe · pendiente hasta el primer pago</option><option value="local">Acuerdo local · sin cobros automáticos</option></select></div>
      <div className="field"><label htmlFor="new-sub-name">Nombre visible</label><input id="new-sub-name" value={draft.display_name} onChange={event=>setDraft({...draft,display_name:event.target.value})}/></div>
      <div className="field"><label htmlFor="new-sub-period">Periodicidad</label><select id="new-sub-period" value={draft.billing_interval_months} onChange={event=>setDraft({...draft,billing_interval_months:Number(event.target.value)})}>{[1,3,6,12,24].map(month=><option key={month} value={month}>{month} {month===1?'mes':'meses'}</option>)}</select></div>
      {draft.payment_provider==='stripe'?<>
        <div className="field"><label htmlFor="new-sub-email">Correo del pagador</label><input id="new-sub-email" type="email" value={draft.payer_email} onChange={event=>setDraft({...draft,payer_email:event.target.value})}/></div>
        <label className="check"><input type="checkbox" checked={draft.stripe_tax_enabled} onChange={event=>setDraft({...draft,stripe_tax_enabled:event.target.checked})}/> Usar Stripe Tax (opcional)</label>
        <p className="helper">El ciclo comienza al confirmar el primer pago. La cuota se cobra por adelantado y los excesos en la renovación siguiente. Sin Stripe Tax no se calculan ni añaden impuestos en Stripe.</p>
      </>:<><div className="field"><label htmlFor="new-sub-date">Fecha de alta</label><input id="new-sub-date" type="date" value={draft.starts_on} onChange={event=>setDraft({...draft,starts_on:event.target.value})}/></div>
        <label className="check"><input type="checkbox" checked={draft.active} onChange={event=>setDraft({...draft,active:event.target.checked})}/> Suscripción activa</label></>}
      <div className="field full"><span className="field label">Restaurantes incluidos</span><div className="grid grid-3">{restaurants.map(restaurant=><label className="check" key={restaurant.id}><input type="checkbox" checked={draft.restaurant_ids.includes(restaurant.id)} onChange={event=>setDraft({...draft,restaurant_ids:event.target.checked?[...draft.restaurant_ids,restaurant.id]:draft.restaurant_ids.filter(id=>id!==restaurant.id)})}/>{restaurant.name}</label>)}</div>
        <span className="helper">Un pagador por suscripción. Al pagar, el acuerdo local anterior se cerrará conservando su historial. La salida de una sede no reduce la cuota del pool.</span></div>
    </div>
    <div className="form-footer"><span role="status" className="error-text">{message}</span><button className="button button-primary" disabled={pending} onClick={save}>{pending?'Guardando…':'Crear suscripción'}</button></div>
  </div>;
}
