# Product

<!-- impeccable:product-schema 1 -->

## Platform

adaptive

## Stack

Expo, React Native, TypeScript and Expo Router. The same source targets web first and later Android and iOS. The web artifact is a static export for `app.alchify.co` and connects to the independent API selected for each restaurant.

## Users

Restaurant staff, primarily waiters using shared restaurant credentials on phones and tablets during active service. They need to understand the current reservation state and act in seconds, often one-handed and under interruption.

## Product Purpose

Alchify Aplicacion is the operational client for the reservation system. It lets restaurant staff authenticate, review the daily agenda, create and update reservations, manage assigned tables, finish a sitting early, cancel reservations, notify guests when explicitly requested, and react to reservations handled by the Alchify assistant.

## Positioning

The app is not a generic booking dashboard: it operates directly on Alchify's live PostgreSQL reservation and table-allocation rules, while allowing staff to override table capacity recommendations without ever allowing a physical table overlap.

## Operating Context

- Mobile-first use in a busy restaurant, with tablet and desktop support.
- Shared restaurant account in V1.
- Comedor and Terraza are the current locations; Alchify initially assigns tables automatically.
- Staff can replace that assignment, see remaining capacity, and end an active sitting early to release its tables.
- Assistant reservation events must reach a shared notification centre and subscribed devices.

## Capabilities and Constraints

- Full reservation CRUD means create, read, update, cancel, and finish; there is no hard delete.
- Manual assignments may be below party capacity after a warning, but overlapping assignments are always rejected.
- Customer notifications are opt-in per operation; a delivery failure never rolls back the reservation change.
- Assistant-created, modified, and cancelled reservations generate persistent in-app events plus push delivery.
- Push content may show guest name, phone, date, time, party size, location, and tables; confirmation codes stay private inside the authenticated app.
- Web data is online-only. Reservation or guest data must not be persisted in offline caches.
- Staff only enter the shared username and password for their restaurant; the username selects its dedicated backend internally without exposing a customer list.
- The authenticated restaurant is remembered to restore its session, and access and refresh tokens are isolated between restaurants.
- Native push validation is deferred until Android/iOS credentials and builds exist.

## Brand Commitments

- Alchify is the primary brand.
- Inherit the established charcoal, warm ivory, and hospitality-copper identity from the corporate Alchify surface.
- The operational product must feel calm, fast, precise, hospitable, and trustworthy; avoid generic AI imagery, neon cyber styling, decorative dashboards, and gamification.

## Evidence on Hand

- The production-oriented FastAPI backend and PostgreSQL schema live in `../Restaurantes/RestaurantesBackend`.
- The established Alchify product and design records, logos, and visual implementation live in `../AlchifyWeb`.
- Current restaurant configuration exposes Comedor, Terraza, active tables, reservation duration, and party limits.

## Product Principles

1. Make the next operational decision obvious.
2. Preserve database truth under concurrency.
3. Warn clearly without blocking legitimate staff overrides.
4. Keep customer data visible only where the confirmed workflow requires it.
5. Build universal behavior first and isolate unavoidable platform adapters.

## Accessibility & Inclusion

Meet WCAG AA on web, preserve system text scaling, support keyboard navigation, never encode state with color alone, respect reduced motion, and use touch targets appropriate for one-handed mobile operation.
