'use client';
import { useState, useTransition } from 'react';
import { useRouter } from 'next/navigation';
import { checkoutAction, cancelSubscriptionAction, stripeTaxAction, retryPaymentAction, reconcilePaymentAction, retryStripeEventAction } from '@/server/payment-actions';

function ActionButton({label,action,confirmation}:{label:string;action:()=>Promise<{error?:string}>;confirmation?:string}) {
  const [pending,startTransition]=useTransition();
  const [message,setMessage]=useState('');
  const router=useRouter();
  return <span style={{display:'inline-flex',flexDirection:'column',gap:4}}><button className="button" type="button" disabled={pending} onClick={()=>{
    if (confirmation && !window.confirm(confirmation)) return;
    setMessage('');
    startTransition(async()=>{try {const result=await action();setMessage(result.error??'Operación completada.');router.refresh();}
      catch {setMessage('No se pudo completar. Consulta las operaciones pendientes antes de reintentar.');}});
  }}>{pending?'Procesando…':label}</button><span role="status" className="helper">{message}</span></span>;
}
export function CancellationButtons({id,scheduled=false}:{id:number;scheduled?:boolean}) {
  return <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
    {!scheduled && <ActionButton label="Cancelar al vencimiento" action={()=>cancelSubscriptionAction(id,'period_end')}
      confirmation="La contratación completa y todos sus restaurantes terminarán al vencimiento. Se cobrarán los excesos finales, sin otra cuota fija. ¿Confirmar?"/>}
    <ActionButton label="Cancelar inmediatamente" action={()=>cancelSubscriptionAction(id,'immediate')}
      confirmation="La contratación completa terminará ahora. Se liquidarán los excesos pendientes, sin devolución automática de la cuota. Los servicios técnicos conservarán su configuración. ¿Confirmar?"/>
  </div>;
}
export function CheckoutButtons({id,url}:{id:number;url:string|null}) {
  const [message,setMessage]=useState('');
  return <div style={{display:'flex',gap:8,flexWrap:'wrap'}}>
    <ActionButton label={url?'Regenerar enlace':'Generar enlace de pago'} action={()=>checkoutAction(id,Boolean(url))}
      confirmation={url?'Se invalidará el enlace anterior y se generará otro. ¿Continuar?':undefined}/>
    {url && <><a className="button" href={url} target="_blank" rel="noreferrer">Abrir enlace</a>
      <button className="button" onClick={async()=>{try {await navigator.clipboard.writeText(url);setMessage('Enlace copiado.');}catch {setMessage('Selecciona y copia el enlace que aparece debajo.');}}}>Copiar enlace</button>
      <input aria-label="Enlace de pago para copiar" readOnly value={url} style={{width:'100%'}}/></>}
    <span role="status">{message}</span>
  </div>;
}
export function TaxButton({id,enabled}:{id:number;enabled:boolean}) {
  return <ActionButton label={enabled?'Desactivar Stripe Tax':'Activar Stripe Tax'} action={()=>stripeTaxAction(id,!enabled)}
    confirmation={enabled?'Las próximas facturas dejarán de usar Stripe Tax. Las ya emitidas se conservan. ¿Confirmar?':'Confirma que has configurado dirección, categoría fiscal y registros en Stripe. Se añadirán los impuestos aplicables a las próximas facturas. Si hay un enlace sin pagar, quedará invalidado. ¿Activar?'} />;
}
export function RetryPaymentButton({id}:{id:string}) {return <ActionButton label="Reintentar operación" action={()=>retryPaymentAction(id)}/>;}
export function RetryEventButton({id}:{id:string}) {return <ActionButton label="Reintentar evento" action={()=>retryStripeEventAction(id)}/>;}
export function ReconcileButton({id}:{id:number}) {return <ActionButton label="Sincronizar con Stripe" action={()=>reconcilePaymentAction(id)}/>;}
