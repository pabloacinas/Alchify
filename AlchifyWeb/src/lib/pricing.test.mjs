import assert from "node:assert/strict";
import test from "node:test";
import { buildProposalDetails, defaultSelection, getMonthlyTotal, minutePackages, whatsappPackages } from "./pricing.ts";

test("the initial AI proposal excludes optional channels", () => {
  const details = buildProposalDetails(defaultSelection);
  assert.equal(getMonthlyTotal(defaultSelection), 99.99);
  assert.equal(details.Plan, "Alchify AI");
  assert.match(details["Minutos solicitados"], /500 min/);
  assert.equal(details["WhatsApp AI"], "No solicitado");
  assert.equal(details.SMS, "No solicitado");
});

test("the proposal includes selected volumes and adds each channel once", () => {
  const selection = { ...defaultSelection, minutes: 1000, whatsappMessages: 1000, smsMessages: 100 };
  const details = buildProposalDetails(selection);
  assert.equal(getMonthlyTotal(selection), 172.97);
  assert.match(details["Minutos solicitados"], /1000 min/);
  assert.match(details["WhatsApp AI"], /1000 mensajes/);
  assert.match(details.SMS, /100 SMS/);
  assert.match(details["Importe mensual solicitado"], /172,97/);
});

test("switching to App omits calls while retaining optional channels", () => {
  const selection = { ...defaultSelection, plan: "app", minutes: 3000, whatsappMessages: 3000, smsMessages: 100 };
  const details = buildProposalDetails(selection);
  assert.equal(getMonthlyTotal(selection), 141.98);
  assert.equal(details["Minutos solicitados"], "Sin asistente de llamadas");
  assert.match(details["WhatsApp AI"], /3000 mensajes/);
  assert.equal("Sistema de Reservas" in details, false);
  assert.equal("Plan o servicios de interés" in details, false);
});

test("Enterprise requests a custom quote without a fixed total", () => {
  const selection = { ...defaultSelection, plan: "enterprise", smsMessages: 100 };
  const details = buildProposalDetails(selection);
  assert.equal(getMonthlyTotal(selection), null);
  assert.equal(details["Minutos solicitados"], "A medida");
  assert.equal(details["Importe mensual solicitado"], "Precio personalizado");
});

test("a larger SMS package changes both the quote and the requested volume", () => {
  const selection = { ...defaultSelection, minutes: 1000, whatsappMessages: 1000, smsMessages: 500 };
  const details = buildProposalDetails(selection);
  assert.equal(getMonthlyTotal(selection), 208.97);
  assert.match(details.SMS, /500 SMS/);
  assert.match(details.SMS, /48,99/);
  const withoutSms = { ...selection, smsMessages: 0 };
  assert.equal(getMonthlyTotal(withoutSms), 159.98);
  assert.equal(buildProposalDetails(withoutSms).SMS, "No solicitado");
});

test("App can request the largest SMS package without paying for calls", () => {
  const selection = { ...defaultSelection, plan: "app", minutes: 3000, smsMessages: 1000 };
  assert.equal(getMonthlyTotal(selection), 142.99);
  assert.match(buildProposalDetails(selection).SMS, /1000 SMS/);
  assert.match(buildProposalDetails(selection).SMS, /93,99/);
});

test("WhatsApp starts at 29.99 and keeps the package increments in the proposal", () => {
  assert.equal(whatsappPackages[0].price, 29.99);
  assert.equal(whatsappPackages[1].price, 34.99);
  assert.equal(whatsappPackages.at(-1).price, 79.99);
  const selection = { ...defaultSelection, whatsappMessages: 500 };
  assert.equal(getMonthlyTotal(selection), 129.98);
  assert.match(buildProposalDetails(selection)["WhatsApp AI"], /29,99/);
});

test("every AI package keeps .99 pricing and adds 20 EUR per 500 minutes", () => {
  assert.deepEqual(minutePackages.map((item) => item.amount), [500, 1000, 1500, 2000, 2500, 3000]);
  for (const [index, item] of minutePackages.entries()) {
    const price = (9999 + index * 2000) / 100;
    assert.equal(item.price, price);
    const selection = { ...defaultSelection, minutes: item.amount };
    assert.equal(getMonthlyTotal(selection), price);
    assert.match(buildProposalDetails(selection)["Minutos solicitados"], new RegExp(price.toFixed(2).replace(".", ",")));
  }
});

test("500 additional WhatsApp messages add 10 EUR", () => {
  for (let index = 2; index < whatsappPackages.length; index++) {
    assert.equal(Math.round((whatsappPackages[index].price - whatsappPackages[index - 2].price) * 100), 1000);
  }
});
