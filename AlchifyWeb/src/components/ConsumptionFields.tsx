"use client";

import { formatMoney, minutePackages, whatsappPackages } from "@/lib/pricing";
import { usePlanSelection } from "./PlanSelectionProvider";

export default function ConsumptionFields({ prefix, showVoice }: { prefix: string; showVoice: boolean }) {
  const { selection, setSelection } = usePlanSelection();
  return (
    <div className="consumption-fields">
      {showVoice && (
        <div className="consumption-field">
          <label htmlFor={`${prefix}-minutes`}>Minutos de Alchify AI</label>
          <select
            id={`${prefix}-minutes`}
            name="callMinutes"
            value={selection.minutes}
            onChange={(event) => setSelection((current) => ({ ...current, plan: "ai", minutes: Number(event.target.value) }))}
          >
            {minutePackages.map((item) => (
              <option key={item.amount} value={item.amount}>{item.amount.toLocaleString("es-ES")} min · {formatMoney(item.price)}/mes</option>
            ))}
          </select>
          <p>Exceso: 0,20 €/minuto</p>
        </div>
      )}
      <div className="consumption-field">
        <label htmlFor={`${prefix}-whatsapp`}>Mensajes de WhatsApp IA</label>
        <select
          id={`${prefix}-whatsapp`}
          name="whatsappMessages"
          value={selection.whatsappMessages}
          onChange={(event) => setSelection((current) => ({ ...current, whatsappMessages: Number(event.target.value) }))}
        >
          <option value={0}>Sin WhatsApp IA</option>
          {whatsappPackages.map((item) => (
            <option key={item.amount} value={item.amount}>{item.amount.toLocaleString("es-ES")} mensajes · {formatMoney(item.price)}/mes</option>
          ))}
        </select>
        <p>Exceso: 0,04 €/mensaje</p>
      </div>
      <div className="consumption-field">
        <label htmlFor={`${prefix}-sms`}>Confirmaciones por SMS</label>
        <select
          id={`${prefix}-sms`}
          name="smsPackage"
          value={selection.sms ? "100" : "0"}
          onChange={(event) => setSelection((current) => ({ ...current, sms: event.target.value === "100" }))}
        >
          <option value="0">Sin SMS</option>
          <option value="100">100 SMS · 12,99 €/mes</option>
        </select>
        <p>Exceso: 0,10 €/mensaje</p>
      </div>
    </div>
  );
}
