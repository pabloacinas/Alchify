# Alchify Web — Product Context

## Positioning

Alchify is a complete reservation management and automation system for restaurants. It combines one shared reservation engine with three operational channels:

1. **AI call assistant** — the base service in every plan.
2. **Alchify App** — available with different capabilities depending on the plan.
3. **AI WhatsApp chatbot** — an independent add-on.

Voice, app and WhatsApp share restaurant context, availability, reservation rules and the same operational source of truth.

## Services

### AI call assistant

- Answers calls using natural real-time voice.
- Answers questions about menu, hours, allergens and restaurant-specific context.
- Creates, modifies and cancels reservations.
- Checks availability and uses the configured table-allocation rules.
- Can send automatic confirmations by SMS or WhatsApp.

### Alchify App

- Basic: limited reservation-request inbox. Staff accept or cancel requests and manage reservations and table assignment manually.
- Complete: full agenda, reservation lifecycle, availability and automatic/manual table assignment.
- Integrated: the restaurant keeps its existing reservation software and Alchify connects through a tailored integration.

### AI WhatsApp chatbot

- Independent add-on available for every plan.
- Answers questions using restaurant-specific context.
- Creates, modifies and cancels reservations through conversation.
- Summarises relevant changes and requests confirmation before applying them.

The WhatsApp chatbot must never be confused with the limited volume of automatic WhatsApp notifications included in every plan.

## Plans

The public website shows no final prices, call-minute counts or message counts.

- **Basic:** call assistant, limited Alchify App inbox, limited call minutes, SMS and automatic WhatsApp messages.
- **Complete:** call assistant, full Alchify App and automated reservation/table flow, limited call minutes, SMS and automatic WhatsApp messages.
- **Integrated:** call assistant and tailored connection to existing reservation software, limited call minutes, SMS and automatic WhatsApp messages.

Available add-ons: more call minutes, more SMS, more automatic WhatsApp messages and the AI WhatsApp chatbot.

## Website structure

1. Hero.
2. Product / shared system explanation.
3. Services.
4. Interactive demonstrations: call, agenda, tables and WhatsApp.
5. Voice auditions using the existing greeting recordings.
6. ROI calculator.
7. Plans without final prices or consumption figures.
8. Proposal request.

## Communication rules

- Lead with functionality and evidence. Keep copy short.
- The voice assistant remains the base product but the company is not positioned as voice-only.
- Do not claim generic plug-and-play integrations. Existing-software integrations are assessed and implemented for each case.
- Do not invent prices, included volumes, onboarding times, metrics or compatibility claims.
- Keep the application login, voice playback, call demo, reservation demo, table demo, calculator and contact form working.

## Visual system

`DESIGN.md` is normative. Use the Alchify 2026 editorial system: orange `#ff5a1f`, black `#11100f`, paper `#fffaf3` and white; square geometry; flat surfaces; strong Outfit typography; thin rules; no gradients, glow, blur, glassmorphism, large shadows or pill-card language.


## Current product exploration routes

- `/`: interactive overview, services, app-first demo hub, calculator, plans and proposal form.
- `/aplicacion`: shared read-only dataset, agenda filters, Basic request inbox,
  table occupancy and reservation details. The combined preview compares views
  from different plans; it is not a claim that Basic includes agenda/table management.
- `/asistente-llamadas`: illustrated call workflows and optional greeting auditions.
- `/whatsapp`: guided, illustrative conversation examples; no live chatbot API.

The call and chat scenarios are independent examples. Changes in an example do
not alter the read-only app dataset. Basic requests never occupy tables. The
calculator uses editable assumptions; it does not guarantee recovered revenue,
profit or measured savings. Integrations require case-by-case assessment.

Implementation evidence: app `agenda.tsx`, `mesas.tsx`, `reserva.tsx`,
`solicitudes.tsx` and `solicitud.tsx`; backend `voice/live/tools.py` and
`whatsapp_chatbot/agent.py`, `reservation_flows.py`. Availability precedes name
collection; proposals need explicit confirmation before a write.
