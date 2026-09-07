<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

## Alchify visual system

Before any UI, landing-page or styling change in `AlchifyWeb`, read `DESIGN.md` and treat it as normative.

The current brand direction is the **Alchify 2026 editorial system**: `#ff5a1f` orange, `#11100f` black, `#fffaf3` paper and white; square geometry; flat surfaces; strong Outfit typography; thin rules; no gradients, glow, blur, glassmorphism, large shadows or pill-card language.

Do not revive the previous Impeccable-era “Hospitality Acoustics” amber/copper/obsidian aesthetic. Existing legacy Tailwind classes are normalized by `src/app/globals.css` for compatibility, but new code should use the canonical Alchify colors and geometry directly.

Preserve existing functionality during visual work, especially application access, voice playback, interactive demo and reservation flows.

