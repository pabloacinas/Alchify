# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js 15 (App Router), TypeScript, Tailwind CSS, ESLint, React 19.

## Users

Primary users are restaurant owners, general managers, and operations directors who want to eliminate missed phone calls, automate table reservations 24/7, and optimize front-of-house workflow without losing the personal touch of human hospitality.

## Product Purpose

Alchify is an AI-powered conversational phone assistant and intelligent reservation manager tailored for restaurants. The website (`alchi-web`) serves as the primary B2B commercial platform: educating restaurant decision-makers, demonstrating real-time call-to-reservation automation, building trust, and converting visitors into qualified demo requests.

## Positioning

Unlike rigid IVR phone trees, generic chatbot widgets, or complex legacy software, Alchify provides natural, human-like voice conversations via phone (powered by real-time voice AI), handles complex reservation logic (multi-table allocation, alternative time suggestions, WhatsApp/SMS confirmations), and fully adapts to any restaurant's specific menu, hours, and table rules.

## Operating Context

Restaurant decision-makers evaluating Alchify on mobile or desktop during or outside operational hours. They require immediate proof of voice quality, clear explanation of custom implementation paths, and a direct method to request a personalized proposal or demo.

## Capabilities and Constraints

- **Core Engine & Database**: Alchify currently features its own real database to manage table availability, reservation status, and table assignments. Connections with external software, apps, calendars, or third-party systems are offered as tailored custom integrations studied per project, NOT automatic compatibility.
- **Live Interactive Call Demo**: A single, comprehensive, highly convincing interactive demo scenario showing a voice call turning into a confirmed reservation in real time (component architected to support adding more scenarios later).
- **Key Feature Showcase**:
  1. Natural voice interaction without rigid IVR menus.
  2. Accurate Q&A regarding menu, schedules, services, and restaurant specifics.
  3. Creation, modification, and cancellation of reservations handled naturally over the phone call.
  4. Real-time availability checks that avoid incompatible assignments within the system.
  5. Intelligent allocation of one or more tables based on party size.
  6. Alternative schedule proposals when requested time slots are full.
  7. Multi-channel confirmation via WhatsApp (with reply handling to confirm/cancel pending requests) or SMS.
  8. Full customization per restaurant: brand identity, initial greeting, tone, menu, hours, operational rules, and table layouts.
  9. Tailored implementation: connection to existing reservation systems when technically feasible, or developing and deploying a full digital reservation system for restaurants currently using paper ledgers or spreadsheets (admin interfaces built to order per project needs).
- **Lead Generation Form**: Captures Name, Restaurant Name, City, Work Email, Optional Phone, Current Reservation System, and Specific Needs. Sends leads securely via backend server-side environment variables without exposing admin email publicly. Guarantees personalized response SLA in under 24 hours.
- **Strict Anti-Claims (Do Not Claim)**:
  - NO mention of automatic TPV / POS integrations.
  - NO mention of automated waitlist features ("listas de espera").
  - NO claim of complete reservation modifications solely via WhatsApp (modifications are handled over phone conversations; WhatsApp confirms or cancels pending requests).
  - NO guaranteed turnkey administrative dashboards as standard defaults.
  - NO fixed onboarding deadlines (e.g., "48-72 hours" or "3 days"). Always state: "El tiempo de implantación depende del nivel de personalización y de las integraciones necesarias."
  - NO FAQs regarding call transferring, silencing the agent, or live manual takeovers over the line.

## Brand Commitments

- **Brand Name**: **Alchify - Asistencia Telefónica Inteligente** is the company and overarching B2B service/platform name. **Alchi** is the name of the AI conversational voice assistant persona that actually communicates with diners over the phone.
- **Tone & Identity**: Warm, hospitable, professional, reliable, and premium.
- **Visual Language & Studio Pacing**:
  - *Hybrid Background Rhythm*: Light, warm, and inviting hospitality background for informational sections (features, process, FAQ). Deep obsidian/charcoal dark background reserved strictly for high-impact experiences: Hero, Interactive Demo, and Final CTA banner.
  - *Accents*: Warm amber and hospitality copper.
  - *Visual Assets*: Voice waveforms, active call streams, real-time transcriptions, table availability matrices, and WhatsApp confirmation previews.
- **Anti-Patterns**: STRICTLY BANNED generic AI tropes (no robots, digital brains, glowing circuit boards, neon blue/purple cyber gradients, or invented call metrics).

## Evidence on Hand

- Core Python & Gemini Live backend (`NucleoAlchi` and `ServidorTelefonia`) in parent workspace proving real-time phone call and WhatsApp reservation capability.
- Backend lead dispatch target configured securely via server environment variables (< 24h response SLA).

## Product Principles

1. **Hospitality First**: Voice and UI feel warm, attentive, and natural—never like cold software or robotic IVR menus.
2. **Honest Precision & Proof Over Promises**: Clear separation between ready-to-deploy core features and bespoke integrations. Show real call audio, live transcription streams, and actual reservation flows.
3. **Adaptable to Any Restaurant**: Designed to fit fine dining, pizzerias, traditional taverns, or modern bistros without forcing a rigid template.
4. **Frictionless Lead Path**: Every section guides the restaurant owner toward a clear, confidence-building demo request.

## Accessibility & Inclusion

WCAG 2.1 AA compliance, high-contrast readable text across both light and dark sections, full keyboard navigation, accessible media controls for call demos, aria-labels for audio streams.
