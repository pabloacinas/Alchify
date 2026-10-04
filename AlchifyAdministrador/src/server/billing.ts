import type { Component, UsageEvent } from '@/lib/types';

export function dateOnly(value: string | Date) {
  if (value instanceof Date) return value.toISOString().slice(0, 10);
  const isoPrefix = /^\d{4}-\d{2}-\d{2}/.exec(value)?.[0];
  if (isoPrefix) return isoPrefix;
  const parsed = new Date(value);
  if (Number.isNaN(parsed.valueOf())) throw new RangeError('Invalid billing date');
  return parsed.toISOString().slice(0, 10);
}

export function addMonths(dateValue: string, months: number) {
  const source = new Date(`${dateValue}T00:00:00Z`);
  const target = new Date(Date.UTC(source.getUTCFullYear(), source.getUTCMonth() + months, 1));
  const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(source.getUTCDate(), lastDay));
  return target.toISOString().slice(0, 10);
}

export function calendarDate(now: Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now);
  const part = (type: string) => parts.find((value) => value.type === type)!.value;
  return `${part('year')}-${part('month')}-${part('day')}`;
}

export function currentCycle(startsOn: string, intervalMonths: number, today = new Date().toISOString().slice(0, 10)) {
  const startDate = new Date(`${startsOn}T00:00:00Z`);
  const todayDate = new Date(`${today}T00:00:00Z`);
  if (todayDate < startDate) return { start: startsOn, end: addMonths(startsOn, intervalMonths) };
  const elapsedMonths = (todayDate.getUTCFullYear() - startDate.getUTCFullYear()) * 12
    + todayDate.getUTCMonth() - startDate.getUTCMonth();
  let elapsedIntervals = Math.max(0, Math.floor(elapsedMonths / intervalMonths));
  let start = addMonths(startsOn, elapsedIntervals * intervalMonths);
  if (start > today) {
    elapsedIntervals = Math.max(0, elapsedIntervals - 1);
    start = addMonths(startsOn, elapsedIntervals * intervalMonths);
  }
  return { start, end: addMonths(startsOn, (elapsedIntervals + 1) * intervalMonths) };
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
