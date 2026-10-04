import Link from 'next/link';
import { requireSession } from '@/server/auth';
import { paymentDashboard } from '@/server/payments';
import { fixedMinor } from '@/server/payment-contract';
import { DeviceDateTime } from '@/components/device-date-time';
import { CheckoutButtons,CancellationButtons,TaxButton,RetryPaymentButton,RetryEventButton,ReconcileButton } from '@/components/payment-controls';

export const dynamic='force-dynamic';
const money=(amount:number,currency:string)=>new Intl.NumberFormat('es-ES',{style:'currency',currency}).format(amount/100);
const statusLabels:Record<string,string>={active:'Al corriente',pending_payment:'Pendiente de primer pago',past_due:'Pago pendiente',incomplete:'Pago sin completar',unpaid:'Impagada',canceled:'Cancelada',checkout_expired:'Enlace caducado',incomplete_expired:'Primer pago caducado',draft:'Borrador',open:'Pendiente',paid:'Pagada',void:'Anulada',uncollectible:'Incobrable'};
export default async function PagosPage() {
  await requireSession();
  const data=await paymentDashboard();
  return <div className="workspace">
    <div className="topbar"><div><h1>Pagos y suscripciones</h1><p className="lede">Cuota anticipada y excesos del ciclo anterior en cada renovación.</p></div><Link className="button button-primary" href="/planes">Crear desde un plan</Link></div>
    {!process.env.STRIPE_SECRET_KEY && <div className="notice">Stripe aún no está configurado. Añade las variables de servidor y el webhook antes de generar enlaces.</div>}
    <p>Stripe Tax está desactivado por defecto. Sin activarlo, Stripe cobra los importes configurados sin añadir impuestos.</p>
    <div className="grid grid-2">{data.subscriptions.map(sub=>{
      const ended=Boolean(sub.cancellation_effective_at && new Date(sub.cancellation_effective_at)<=new Date());
      return <section className="panel" key={sub.id}>
        <div className="section-head"><h3>#{sub.id} · {sub.display_name || sub.agreement_snapshot?.name || sub.plan_id}</h3><span className="badge">{ended?'Terminada':sub.cancellation_effective_at?'Baja programada':sub.payment_provider==='local'?(sub.active?'Acuerdo local activo':'Acuerdo local inactivo'):statusLabels[sub.payment_status??'']??sub.payment_status}</span></div>
        {sub.agreement_snapshot && <p><strong>{money(fixedMinor(sub.agreement_snapshot),sub.agreement_snapshot.currency)}</strong> cada {sub.billing_interval_months} mes(es), más excesos del ciclo anterior.</p>}
        {sub.payer_email && <p>Pagador: {sub.payer_email}</p>}
        {sub.members.map(member=><p key={member.restaurant_id}>{member.name}{member.cancellation_effective_at&&<> · Baja efectiva: <DeviceDateTime value={member.cancellation_effective_at}/></>}</p>)}
        {!sub.members.length&&sub.pending_restaurant_ids.length>0&&<p>Restaurantes pendientes de alta: {sub.pending_restaurant_ids.join(' · ')}</p>}
        {sub.period_end && <p>Fin del periodo: <DeviceDateTime value={sub.period_end}/></p>}
        {sub.cancellation_effective_at && <p>Baja efectiva: <DeviceDateTime value={sub.cancellation_effective_at}/></p>}
        {sub.payment_provider==='stripe' && <>
          <p>Stripe Tax: {sub.stripe_tax_enabled?'activado':'desactivado'}</p>
          {!ended && !sub.cancellation_effective_at && <TaxButton id={sub.id} enabled={sub.stripe_tax_enabled}/>}
          {!sub.stripe_subscription_id && !sub.cancellation_effective_at && <CheckoutButtons id={sub.id} url={sub.checkout_url}/>}
          {sub.checkout_expires_at && !sub.stripe_subscription_id && <p>El enlace caduca: <DeviceDateTime value={sub.checkout_expires_at}/></p>}
          {(sub.checkout_session_id||sub.stripe_subscription_id) && <ReconcileButton id={sub.id}/>}
        </>}
        {!ended && (sub.active||sub.payment_provider==='stripe') && <CancellationButtons id={sub.id} scheduled={Boolean(sub.cancellation_effective_at)}/>}
        <p><Link href={'/planes/'+sub.plan_id}>Ver plan</Link></p>
      </section>;
    })}</div>
    <section className="panel" style={{marginTop:24}}><h2>Facturas y cobros</h2>{!data.invoices.length?<p>Todavía no hay facturas sincronizadas.</p>:<div style={{overflowX:'auto'}}><table><thead><tr><th>Suscripción</th><th>Fecha</th><th>Estado</th><th>Total con impuestos</th><th>Cobrado</th><th>Documentos</th></tr></thead><tbody>{data.invoices.map(invoice=><tr key={invoice.stripe_invoice_id}><td>#{invoice.subscription_id}</td><td><DeviceDateTime value={invoice.created_at}/></td><td>{statusLabels[invoice.status]??invoice.status}</td><td>{money(invoice.total_minor,invoice.currency)}</td><td>{money(invoice.paid_minor,invoice.currency)}</td><td>{invoice.hosted_url&&<a href={invoice.hosted_url} target="_blank" rel="noreferrer">Abrir / pagar factura</a>} {invoice.pdf_url&&<a href={invoice.pdf_url} target="_blank" rel="noreferrer">PDF</a>}</td></tr>)}</tbody></table></div>}</section>
    <section className="panel" style={{marginTop:24}}><h2>Operaciones pendientes</h2>{!data.operations.length&&!data.events.length?<p>Sin operaciones pendientes.</p>:<>
      {data.operations.map(op=><div key={op.id}><p>Suscripción #{op.subscription_id} · {op.kind} · {op.error??'Pendiente de sincronización'}</p><RetryPaymentButton id={op.id}/></div>)}
      {data.events.map(event=><div key={event.id}><p>{event.event_type} · {event.error}</p>{event.id.startsWith('evt_')&&<RetryEventButton id={event.id}/>}</div>)}
    </>}</section>
  </div>;
}
