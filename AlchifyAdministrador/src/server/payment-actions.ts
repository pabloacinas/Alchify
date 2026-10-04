'use server';
import { revalidatePath } from 'next/cache';
import { z } from 'zod';
import { auditContext } from './auth';
import { enqueuePaymentOperation, processPaymentOperation, reconcileSubscription, processStripeEvent } from './payments';
import { stripeClient } from './stripe';

const refresh = () => { revalidatePath('/pagos'); revalidatePath('/planes'); revalidatePath('/inicio'); revalidatePath('/consumo'); };
async function run(id: number, kind: 'checkout' | 'cancel' | 'tax', payload: Record<string,unknown>) {
  const {session}=await auditContext();
  if (!Number.isSafeInteger(id) || id<=0) return {error:'Suscripción no válida.'};
  try {
    const operationId=await enqueuePaymentOperation(id,kind,payload,session);
    const result=await processPaymentOperation(operationId);
    refresh();
    return {ok:true,...result};
  } catch(error) { refresh(); return {error:error instanceof Error?error.message:'No se pudo completar la operación.'}; }
}
export async function checkoutAction(id:number,regenerate=false) {
  if(typeof regenerate!=='boolean') return {error:'Opción de enlace no válida.'};
  return run(id,'checkout',{regenerate});
}
export async function cancelSubscriptionAction(id:number,mode:'immediate'|'period_end') {
  if (!['immediate','period_end'].includes(mode)) return {error:'Modalidad no válida.'};
  return run(id,'cancel',{mode});
}
export async function stripeTaxAction(id:number,enabled:boolean) {
  if (typeof enabled!=='boolean') return {error:'Opción fiscal no válida.'};
  return run(id,'tax',{enabled});
}
export async function retryPaymentAction(id:string) {
  await auditContext();
  try { z.uuid().parse(id); await processPaymentOperation(id); refresh(); return {ok:true}; }
  catch(error) {return {error:error instanceof Error?error.message:'No se pudo reintentar.'};}
}
export async function reconcilePaymentAction(id:number) {
  await auditContext();
  try { z.number().int().positive().parse(id); await reconcileSubscription(id); refresh(); return {ok:true}; }
  catch(error) {refresh(); return {error:error instanceof Error?error.message:'No se pudo sincronizar.'};}
}
export async function retryStripeEventAction(id:string) {
  await auditContext();
  try { z.string().regex(/^evt_[A-Za-z0-9]+$/).parse(id); await processStripeEvent(await stripeClient().events.retrieve(id)); refresh(); return {ok:true}; }
  catch(error) {return {error:error instanceof Error?error.message:'No se pudo sincronizar el evento.'};}
}
