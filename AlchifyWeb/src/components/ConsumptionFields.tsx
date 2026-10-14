"use client";

import { formatMoney, minutePackages, smsPackages, whatsappPackages } from "@/lib/pricing";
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
          <p>Cada 500 minutos adicionales: +20 €/mes. Exceso: 0,15 €/minuto</p>
        </div>
      )}
      <div className="consumption-field">
        <label htmlFor={`${prefix}-whatsapp`}>Mensajes de WhatsApp AI</label>
        <select
          id={`${prefix}-whatsapp`}
          name="whatsappMessages"
          value={selection.whatsappMessages}
          onChange={(event) => setSelection((current) => ({ ...current, whatsappMessages: Number(event.target.value) }))}
        >
          <option value={0}>Sin WhatsApp AI</option>
          {whatsappPackages.map((item) => (
            <option key={item.amount} value={item.amount}>{item.amount.toLocaleString("es-ES")} mensajes · {formatMoney(item.price)}/mes</option>
          ))}
        </select>
        <p>Cada 500 mensajes adicionales: +10 €/mes. Exceso: 0,04 €/mensaje</p>
      </div>
      <div className="consumption-field">
        <label htmlFor={`${prefix}-sms`}>SMS</label>
        <select
          id={`${prefix}-sms`}
          name="smsPackage"
          value={selection.smsMessages}
          onChange={(event) => setSelection((current) => ({ ...current, smsMessages: Number(event.target.value) }))}
        >
          <option value="0">Sin SMS</option>
          {smsPackages.map((item) => (
            <option key={item.amount} value={item.amount}>{item.amount.toLocaleString("es-ES")} SMS · {formatMoney(item.price)}/mes</option>
          ))}
        </select>
        <p>Exceso: 0,10 €/mensaje</p>
      </div>
    </div>
  );
}
