# Murguy Spatial Portfolio Implementation Plan

> **For agentic workers:** Use scoped parallel implementation with a final architecture review. Preserve the existing uncommitted portfolio changes.

**Goal:** Implement the approved white/blue portfolio with original interactive 3D scenes, a transparent brain scan, Converse shoes, and a contact workspace.

**Architecture:** One lazy-loaded Three.js renderer sits outside transformed page content. Semantic React sections provide scene slots and readable content. Shared motion settings control the renderer and a small independent cursor-bird canvas.

**Tech stack:** React 19, TypeScript, Vite 6, Three.js 0.181, existing React Icons, self-hosted Google Sans Flex.

## Global constraints

- Every shell command uses RTK. All delegates use the Codex models specified in AGENTS.md.
- Source blue: live FigCraft Rectangle 298 `#2C4983`, Rectangle2 299 `#426093`, below Pasted image 297. White `#FFFFFF` follows Antigravity.
- Preserve source facts, project screenshots/links, CV, education, photography, and Miniweather's `LSTM Autoencoder Development` role.
- No em dashes in About. No swarm, audio, scroll interception, or motion-dependent access to content.
- Keep Antigravity's ongoing FigCraft work intact. Read colors without changing its live document.

## Tasks

- [x] Inspect current source and preserve a baseline in `/tmp/murguy-frontend-before`.
- [x] Review ownership, stacking, material transparency, and browser acceptance criteria with architect.
- [x] Read the exact blue fills from the live FigCraft document.
- [ ] Implement scene geometry and lifecycle in `src/components/spatial/`.
  - Public component: `PortfolioScene({ paused: boolean, reducedMotion: boolean })`.
  - Read `data-scene-slot="hero|about|contact"`; use viewport bounds and document positions.
  - Listen to `portfolio:wave`; emit `portfolio:wave-state` with `{ waving: boolean }`.
  - Test scan opacity restoration and bounded two-second waving before implementing motion math.
  - Dispose renderer, geometry/materials, observers, and listeners on unmount; stop RAF outside scene regions.
- [ ] Slice existing components and add `src/portfolio.css`.
  - Keep IDs `home`, `about`, `projects`, `experience`, `skills`, `explorations`, `contact`.
  - Add scene slots, frosted About, source-backed experience, technology logos, and keyboard wave control.
  - Preserve photo dialog functionality and accessible mobile navigation.
- [ ] Integrate `App.tsx`, `HomePage.tsx`, motion context, Google Sans Flex, and white/blue tokens.
  - Mount the fixed renderer outside page transitions. Keep HTML visible while 3D loads or fails.
  - Add fine-pointer-only cursor birds with no click interception; stop on pointer exit, pause, reduced motion, or hidden tab.
  - Test bird orbit bounds and animation stop conditions.
- [ ] Verify build, explicit TypeScript check, lint, motion self-checks, and browser behavior.
  - Inspect desktop/mobile hero, scan, projects, experience, tools, photos, and contact.
  - Check direct contact navigation, forward/reverse scrolling, brain-only scan, Converse silhouette, contact props, gaze, physical hit and keyboard wave, repeat clicks, pause, reduced motion, fallback, and one renderer after StrictMode remount.
- [ ] Architect review of final implementation; fix material findings and hand back a working local preview.

No deployment, commit, or unrelated dependency upgrade is part of this task.
