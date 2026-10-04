/** Money is calculated as integers, never with binary floating point. */
export type AgreementComponent = {
  code: string; name: string; description: string | null; fixed_fee: string;
  meter_code: string | null; included_units: string; unit_label: string | null;
  overage_unit_price: string; enabled: boolean; is_addon: boolean; sort_order: number;
};
export type Agreement = {
  name: string; description: string | null; currency: string;
  interval_months: number; components: AgreementComponent[];
};

export function scaled(value: string | number, places: number): bigint {
  const match = /^(\d+)(?:\.(\d+))?$/.exec(String(value));
  if (!match || (match[2]?.length ?? 0) > places) throw new Error('Importe comercial no válido.');
  return BigInt(match[1]) * 10n ** BigInt(places) + BigInt((match[2] ?? '').padEnd(places, '0') || '0');
}
export function safeMinor(value: bigint): number {
  if (value < 0n || value > BigInt(Number.MAX_SAFE_INTEGER)) throw new Error('Importe fuera de rango.');
  return Number(value);
}
export function fixedMinor(agreement: Agreement): number {
  return safeMinor(agreement.components.filter(c => c.enabled).reduce((sum, c) => sum + scaled(c.fixed_fee, 2), 0n) * BigInt(agreement.interval_months));
}
export function variableLines(agreement: Agreement, usage: Array<{ meter_code: string; quantity: string }>) {
  const meters = new Map<string, { name: string; included: bigint; price: bigint; used: bigint }>();
  for (const component of agreement.components.filter(c => c.enabled && c.meter_code)) {
    const code = component.meter_code!;
    const price = scaled(component.overage_unit_price, 4);
    const meter = meters.get(code) ?? { name: component.name, included: 0n, price, used: 0n };
    if (meter.price !== price) throw new Error(`Los componentes del contador ${code} deben tener el mismo precio de exceso.`);
    meter.included += scaled(component.included_units, 2) * BigInt(agreement.interval_months);
    meters.set(code, meter);
  }
  for (const event of usage) {
    const meter = meters.get(event.meter_code);
    if (meter) meter.used += scaled(event.quantity, 2);
  }
  return [...meters].map(([code, meter]) => {
    const excess = meter.used > meter.included ? meter.used - meter.included : 0n;
    // Units have two decimals, unit prices four: convert scale 6 to cents, half up.
    const amount = safeMinor((excess * meter.price + 5000n) / 10000n);
    return { code, name: meter.name, used: meter.used.toString(), included: meter.included.toString(),
      overage: excess.toString(), unit_price: meter.price.toString(), amount_minor: amount };
  });
}
