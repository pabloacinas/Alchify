export const minutePackages = [
  { amount: 500, price: 99 },
  { amount: 750, price: 119 },
  { amount: 1000, price: 139 },
  { amount: 1500, price: 179 },
  { amount: 2000, price: 219 },
  { amount: 3000, price: 299 },
] as const;

export const whatsappPackages = Array.from({ length: 11 }, (_, index) => ({
  amount: 500 + index * 250,
  price: 20 + index * 5,
}));

export const planNames = { app: "Alchify App", ai: "Alchify AI", enterprise: "Enterprise" } as const;
export type PlanId = keyof typeof planNames;
export type PlanSelection = {
  plan: PlanId;
  minutes: number;
  whatsappMessages: number;
  sms: boolean;
};

export const defaultSelection: PlanSelection = {
  plan: "ai",
  minutes: 500,
  whatsappMessages: 0,
  sms: false,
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

export function getMonthlyTotal(selection: PlanSelection) {
  if (selection.plan === "enterprise") return null;
  const base = selection.plan === "app" ? 49 : getMinutePackage(selection).price;
  return base + (getWhatsappPackage(selection)?.price ?? 0) + (selection.sms ? 12.99 : 0);
}

export function buildProposalDetails(selection: PlanSelection) {
  const minutes = getMinutePackage(selection);
  const whatsapp = getWhatsappPackage(selection);
  const total = getMonthlyTotal(selection);
  return {
    Plan: planNames[selection.plan],
    "Minutos solicitados": selection.plan === "ai"
      ? `${minutes.amount} min/mes · ${formatMoney(minutes.price)}/mes`
      : selection.plan === "enterprise" ? "A medida" : "Sin asistente de llamadas",
    "WhatsApp IA": whatsapp
      ? `${whatsapp.amount} mensajes/mes · ${formatMoney(whatsapp.price)}/mes`
      : "No solicitado",
    SMS: selection.sms ? "100 SMS/mes · 12,99 €/mes" : "No solicitado",
    "Importe mensual solicitado": total === null ? "Precio personalizado" : `${formatMoney(total)}/mes`,
  };
}
