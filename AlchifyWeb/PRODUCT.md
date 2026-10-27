# Alchify Web — Product Context

## Positioning

Alchify is a complete reservation management and automation system for restaurants. It combines one shared reservation engine with three operational channels:

1. **Alchify App** — full reservation, availability, zone and table management.
2. **Alchify AI** — the full app plus the AI call assistant and reservation automation.
3. **WhatsApp AI and SMS** — independent add-ons for App or AI.

Voice, app and WhatsApp share restaurant context and operational persistence. The backend also supports pickup/delivery orders with a structured menu and separate order rules. Those capabilities do not imply that the public reservation demos simulate orders, that every tenant has them enabled, or that new commercial promises/prices may be inferred here.

## Services

### AI call assistant

- Answers calls using natural real-time voice.
- Answers questions about the menu, daily menu, hours, allergens and restaurant-specific context.
- Creates, modifies and cancels reservations.
- When enabled by the restaurant, voice and WhatsApp can prepare and confirm immediate pickup/delivery orders. Order changes after registration are not supported.
- Checks availability and uses the configured table-allocation rules.
- Can send automatic confirmations through separately contracted SMS or WhatsApp add-ons.

### Alchify App

- Web/Android application with a full reservation agenda, shared reservation/order inbox and structured-menu management.
- Availability, zone and table management, manual reservation lifecycle and interactive table map.
- Reports and statistics, and online reservations from the restaurant's website.
- Alchify AI inherits these capabilities and adds automatic reservation, zone and table management and automatic table combinations.
- Enterprise supports multi-venue operations and tailored integrations subject to feasibility.

### AI WhatsApp chatbot

- Independent add-on available for every plan.
- Answers questions using restaurant-specific context.
- Creates, modifies and cancels reservations through conversation.
- Summarises relevant changes and requests confirmation before applying them.

The WhatsApp assistant and automatic WhatsApp confirmations share the add-on's
message package. Only messages sent by the bot consume it; received messages do
not. These metering details are internal context and are not explained on the
public website. Neither WhatsApp nor SMS is included in the base plans.

## Plans

**Current public visibility:** `SHOW_PUBLIC_COMMERCIAL_INFO` in
`src/lib/public-commercial.ts` is `false`. Plans, tariffs, packages, extras,
commercial navigation and guarantee/permanence copy are disabled. Their code and
the reference prices below are retained for reactivation after a rebuild. The
public contact form requests information without a plan, package or quote; the
older proposal-form description below is historical. Demos and the opportunity
calculator remain public. See README.md for reactivation instructions.

When commercial visibility is enabled, the retained pricing interface uses `src/components/PlansSection.tsx`. Cards
contain no consumption sliders. A collapsed block beneath the cards provides
call-minute, WhatsApp-message and optional SMS package selectors. Shared
pricing lives in `src/lib/pricing.ts`; `PlanSelectionProvider` carries the
configuration into the contact form, where it can also be edited.

- **Alchify App:** 49 EUR/month, full reservation management; no call-minute slider.
- **Alchify AI:** recommended; App plus AI calls, full assistant personalization,
  reservation automation and telephone setup adapted to the restaurant. Packages: 500/1,000/1,500/2,000/2,500/3,000
  minutes at 99.99/119.99/139.99/159.99/179.99/199.99 EUR/month. Each additional 500 minutes adds 20 EUR/month. Overage: 0.15 EUR/minute.
- **Enterprise:** custom pricing, AI features, custom volumes, multi-venue
  operations, feasible external integrations and personalized support.
- **WhatsApp AI:** assistant and automatic confirmations, from 500 messages at
  29.99 EUR/month. Each additional 250 messages adds 5 EUR (10 EUR per 500 additional messages), up to 3,000 at 79.99 EUR.
  Overage: 0.04 EUR/message. The selector maximum is the largest public package,
  not a service cap.
- **SMS:** reservation confirmations, from 100 SMS at 12.99 EUR/month. Each
  additional contracted SMS costs 0.09 EUR; packages increase by 100 SMS up to
  1,000 at 93.99 EUR/month. Overage: 0.10 EUR/message. No SMS slider.
- **Additional phone numbers:** 12.99 EUR/month each, sharing the call-minute
  package without adding minutes.

These are public commercial descriptions. Website selectors do not change
subscriptions, billing, backend modes or staff-app access restrictions.

Historical proposal-flow reference (not the current information form): the proposal form sent the selected plan, applicable call minutes, optional
WhatsApp and SMS packages and monthly quote through the existing FormSubmit
endpoint. That historical version no longer asked for the current reservation system or a generic
interest category. App omits call minutes; Enterprise requests custom volumes
in the comments and displays custom pricing. Failed submissions remain on the
form with an error instead of displaying a success message.

## Website structure

1. Hero.
2. Visible interactive demonstrations in order: calls, WhatsApp and Alchify App.
3. Voice auditions using the existing greeting recordings.
4. The problem, ROI calculator, reservation process and real situations.
5. Assisted onboarding.
6. App / AI / Enterprise plans, consumption selectors and independent add-ons.
7. Guarantee and FAQ, including telephone setup: usually retain the existing number
   with call forwarding; configure a switchboard when needed.
8. Proposal request.

## Communication rules

- Lead with functionality and evidence. Keep copy short.
- Distinguish full app management from the AI plan's automatic reservation management.
- Keep SMS and WhatsApp explicitly optional and available for App or AI.
- Do not publish VAT wording, package-renewal rules or metering explanations.
- Do not claim generic plug-and-play integrations. Existing-software integrations are assessed and implemented for each case.
- Do not invent prices, included volumes, onboarding times, metrics or compatibility claims.
- Keep the application login, voice playback, call demo, reservation demo, table demo, calculator and contact form working.

## Visual system

`DESIGN.md` is normative. Use the Alchify 2026 editorial system: orange `#ff5a1f`, black `#11100f`, paper `#fffaf3` and white; square geometry; flat surfaces; strong Outfit typography; thin rules; no gradients, glow, blur, glassmorphism, large shadows or pill-card language.


## Current product exploration routes

- `/`: interactive overview, services, app-first demo hub, calculator, plans and proposal form.
- The home page `#demostracion` has tabs for calls, WhatsApp and the app.
  The app preview shows agenda, pending requests and tables. Pending requests
  do not occupy tables; the AI plan adds automatic management to the full app.
- The home page `#voces` contains the voice auditions.

The call and chat scenarios are independent examples. Changes in an example do
not alter the read-only app dataset. Pending requests never occupy tables. The
calculator uses editable assumptions; it does not guarantee recovered revenue,
profit or measured savings. Integrations require case-by-case assessment.

Implementation evidence: app `agenda.tsx`, `mesas.tsx`, `reserva.tsx`,
`solicitudes.tsx` and `solicitud.tsx`; backend `voice/live/tools.py` and
`whatsapp_chatbot/agent.py`, `reservation_flows.py`. Availability precedes name
collection; proposals need explicit confirmation before a write.
