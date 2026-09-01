import type { Component, UsageEvent } from '@/lib/types';

export function addMonths(dateValue: string, months: number) {
  const source = new Date(`${dateValue}T00:00:00Z`);
  const target = new Date(Date.UTC(source.getUTCFullYear(), source.getUTCMonth() + months, 1));
  const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(source.getUTCDate(), lastDay));
  return target.toISOString().slice(0, 10);
}

export function currentCycle(startsOn: string, intervalMonths: number, today = new Date().toISOString().slice(0, 10)) {
  let start = startsOn;
  let end = addMonths(start, intervalMonths);
  let guard = 0;
  while (today >= end && guard < 240) {
    start = end;
    end = addMonths(start, intervalMonths);
    guard += 1;
  }
  return { start, end };
}

export function calculateEstimate(components: Component[], events: Array<Pick<UsageEvent, 'meter_code' | 'quantity'>>, intervalMonths: number) {
  const enabled = components.filter((component) => component.enabled);
  const fixedMonthly = enabled.reduce((total, component) => total + component.fixed_fee, 0);
  const fixedAmount = fixedMonthly * intervalMonths;
  const meters = new Map<string, { included: number; used: number; overageUnitPrice: number; name: string; unitLabel: string }>();
  for (const component of enabled) {
    if (!component.meter_code) continue;
    const meter = meters.get(component.meter_code) ?? { included: 0, used: 0, overageUnitPrice: component.overage_unit_price, name: component.name, unitLabel: component.unit_label };
    meter.included += component.included_units * intervalMonths;
    meter.overageUnitPrice = Math.max(meter.overageUnitPrice, component.overage_unit_price);
    meters.set(component.meter_code, meter);
  }
  for (const event of events) {
    const meter = meters.get(event.meter_code);
    if (meter) meter.used += event.quantity;
  }
  const meterRows = [...meters.entries()].map(([code, meter]) => {
    const overage = Math.max(meter.used - meter.included, 0);
    return { code, ...meter, remaining: Math.max(meter.included - meter.used, 0), overage, variable: overage * meter.overageUnitPrice };
  });
  const variableAmount = meterRows.reduce((total, meter) => total + meter.variable, 0);
  return { fixedMonthly, fixedAmount, variableAmount, currentTotal: fixedAmount + variableAmount, meters: meterRows };
}
