export const minutePackages = [
  { amount: 500, price: 99.99 },
  { amount: 1000, price: 119.99 },
  { amount: 1500, price: 139.99 },
  { amount: 2000, price: 159.99 },
  { amount: 2500, price: 179.99 },
  { amount: 3000, price: 199.99 },
] as const;

export const whatsappPackages = Array.from({ length: 11 }, (_, index) => ({
  amount: 500 + index * 250,
  price: (2999 + index * 500) / 100,
}));

export const smsPackages = Array.from({ length: 10 }, (_, index) => ({
  amount: (index + 1) * 100,
  price: (1299 + index * 900) / 100,
}));

export const planNames = { app: "Alchify App", ai: "Alchify AI", enterprise: "Enterprise" } as const;
export type PlanId = keyof typeof planNames;
export type PlanSelection = {
  plan: PlanId;
  minutes: number;
  whatsappMessages: number;
  smsMessages: number;
};

export const defaultSelection: PlanSelection = {
  plan: "ai",
  minutes: 500,
  whatsappMessages: 0,
  smsMessages: 0,
};

export const formatMoney = (value: number) =>
  new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency: "EUR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(value);

export function getMinutePackage(selection: PlanSelection) {
  return minutePackages.find((item) => item.amount === selection.minutes) ?? minutePackages[0];
}

export function getWhatsappPackage(selection: PlanSelection) {
  return whatsappPackages.find((item) => item.amount === selection.whatsappMessages);
}

export function getSmsPackage(selection: PlanSelection) {
  return smsPackages.find((item) => item.amount === selection.smsMessages);
}

export function getMonthlyTotal(selection: PlanSelection) {
  if (selection.plan === "enterprise") return null;
  const base = selection.plan === "app" ? 49 : getMinutePackage(selection).price;
  return Math.round((base + (getWhatsappPackage(selection)?.price ?? 0) + (getSmsPackage(selection)?.price ?? 0)) * 100) / 100;
}

export function buildProposalDetails(selection: PlanSelection) {
  const minutes = getMinutePackage(selection);
  const whatsapp = getWhatsappPackage(selection);
  const sms = getSmsPackage(selection);
  const total = getMonthlyTotal(selection);
  return {
    Plan: planNames[selection.plan],
    "Minutos solicitados": selection.plan === "ai"
      ? `${minutes.amount} min/mes · ${formatMoney(minutes.price)}/mes`
      : selection.plan === "enterprise" ? "A medida" : "Sin asistente de llamadas",
    "WhatsApp AI": whatsapp
      ? `${whatsapp.amount} mensajes/mes · ${formatMoney(whatsapp.price)}/mes`
      : "No solicitado",
    SMS: sms ? `${sms.amount} SMS/mes · ${formatMoney(sms.price)}/mes` : "No solicitado",
    "Importe mensual solicitado": total === null ? "Precio personalizado" : `${formatMoney(total)}/mes`,
  };
}
