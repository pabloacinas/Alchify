import 'server-only';
import Stripe from 'stripe';
import { createHmac, timingSafeEqual } from 'node:crypto';

export const STRIPE_API_VERSION = '2026-09-30.endive';
export function stripeClient() {
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) throw new Error('Configura STRIPE_SECRET_KEY en el servidor del administrador.');
  return new Stripe(key, { apiVersion: STRIPE_API_VERSION, timeout: 10_000, maxNetworkRetries: 1 });
}
export function billingBaseUrl() {
  const url = new URL(process.env.BILLING_PUBLIC_URL ?? '');
  if (url.protocol !== 'https:' && !(url.protocol === 'http:' && url.hostname === 'localhost')) throw new Error('BILLING_PUBLIC_URL debe usar HTTPS.');
  return url.origin;
}
export function verifyBridge(body: string, timestamp: string | null, signature: string | null, now = Date.now()) {
  const secret = process.env.BILLING_BRIDGE_SECRET;
  if (!secret || !timestamp || !/^\d+$/.test(timestamp) || !signature || !/^[a-f0-9]{64}$/.test(signature)) return false;
  if (Math.abs(now / 1000 - Number(timestamp)) > 300) return false;
  const expected = createHmac('sha256', secret).update(`${timestamp}.${body}`).digest();
  return timingSafeEqual(expected, Buffer.from(signature, 'hex'));
}
