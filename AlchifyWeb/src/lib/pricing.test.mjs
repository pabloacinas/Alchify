import assert from "node:assert/strict";
import test from "node:test";
import { buildProposalDetails, defaultSelection, getMonthlyTotal } from "./pricing.ts";

test("the initial AI proposal excludes optional channels", () => {
  const details = buildProposalDetails(defaultSelection);
  assert.equal(getMonthlyTotal(defaultSelection), 99);
  assert.equal(details.Plan, "Alchify AI");
  assert.match(details["Minutos solicitados"], /500 min/);
  assert.equal(details["WhatsApp IA"], "No solicitado");
  assert.equal(details.SMS, "No solicitado");
});

test("the proposal includes selected volumes and adds each channel once", () => {
  const selection = { ...defaultSelection, minutes: 1000, whatsappMessages: 1000, sms: true };
  const details = buildProposalDetails(selection);
  assert.equal(getMonthlyTotal(selection), 181.99);
  assert.match(details["Minutos solicitados"], /1000 min/);
  assert.match(details["WhatsApp IA"], /1000 mensajes/);
  assert.match(details.SMS, /100 SMS/);
  assert.match(details["Importe mensual solicitado"], /181,99/);
});

test("switching to App omits calls while retaining optional channels", () => {
  const selection = { ...defaultSelection, plan: "app", minutes: 3000, whatsappMessages: 3000, sms: true };
  const details = buildProposalDetails(selection);
  assert.equal(getMonthlyTotal(selection), 131.99);
  assert.equal(details["Minutos solicitados"], "Sin asistente de llamadas");
  assert.match(details["WhatsApp IA"], /3000 mensajes/);
  assert.equal("Sistema de Reservas" in details, false);
  assert.equal("Plan o servicios de interés" in details, false);
});

test("Enterprise requests a custom quote without a fixed total", () => {
  const selection = { ...defaultSelection, plan: "enterprise", sms: true };
  const details = buildProposalDetails(selection);
  assert.equal(getMonthlyTotal(selection), null);
  assert.equal(details["Minutos solicitados"], "A medida");
  assert.equal(details["Importe mensual solicitado"], "Precio personalizado");
});
