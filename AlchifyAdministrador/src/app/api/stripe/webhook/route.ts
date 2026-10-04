import { stripeClient } from '@/server/stripe';
import { processStripeEvent } from '@/server/payments';

export const runtime='nodejs';
export const maxDuration=60;
export async function POST(request:Request) {
  const secret=process.env.STRIPE_WEBHOOK_SECRET;
  if (!secret || !process.env.STRIPE_SECRET_KEY) return Response.json({error:'Stripe no está configurado.'},{status:503});
  const body=await request.text();
  let event;
  try { event=stripeClient().webhooks.constructEvent(body,request.headers.get('stripe-signature')??'',secret); }
  catch {return Response.json({error:'Firma no válida.'},{status:400});}
  try {await processStripeEvent(event); return Response.json({received:true});}
  catch {return Response.json({error:'Evento pendiente de sincronización.'},{status:503});}
}
