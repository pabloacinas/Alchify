import { z } from 'zod';
import { verifyBridge } from '@/server/stripe';
import { processPaymentOperation } from '@/server/payments';
export const runtime='nodejs';
export const maxDuration=60;
export async function POST(request:Request) {
  const body=await request.text();
  if (!verifyBridge(body,request.headers.get('x-billing-timestamp'),request.headers.get('x-billing-signature'))) return Response.json({error:'No autorizado.'},{status:401});
  let id;
  try {id=z.object({operation_id:z.uuid()}).strict().parse(JSON.parse(body)).operation_id;}
  catch {return Response.json({error:'Operación no válida.'},{status:400});}
  try {await processPaymentOperation(id); return Response.json({ok:true});}
  catch {return Response.json({error:'Operación pendiente.'},{status:503});}
}
