# Dark Portfolio Landing Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `subagent-driven-development` or `executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle the existing portfolio as the reference's dark, cinematic single-page site while keeping Dhimas's real content, local project data, and SwarmReveal animation.

**Architecture:** Reuse the existing React sections and portfolio data, add one reusable HLS video background and one photography Explorations section, and keep animation responsibilities narrow: Framer Motion for component reveals, GSAP ScrollTrigger for gallery parallax and the footer marquee, and the existing SwarmReveal for its canvas effect. Apply the dark visual system through the existing global token and Tailwind v4 CSS setup.

**Tech Stack:** Vite, React 19, TypeScript, Tailwind CSS 4, Framer Motion (installed), GSAP + ScrollTrigger (add), hls.js (add).

## Global Constraints

- Preserve real identity, project descriptions, résumé URL, email, phone, and social links from the current source.
- Set `--bg: 0 0% 4%`, `--surface: 0 0% 8%`, `--text: 0 0% 96%`, `--muted: 0 0% 53%`, and `--stroke: 0 0% 12%`; use `linear-gradient(90deg, #89AACC 0%, #4E85BF 100%)` for the accent.
- Use Inter 300–700 for body text and italic Instrument Serif 400 for display text.
- Keep SwarmReveal wrappers and behavior; map its palette tokens to legible dark-theme colors.
- Use project IDs `miniweather`, `coastal-early-warning`, `mealify`, and `pt-pupuk` for the four Selected Work cards.
- Use `qurban-2024`, `mothers-day-2023`, `nglolang-beach`, and `lembah-manah` for the photography Explorations gallery.
- Do not add Journal entries, numeric Stats, fictional identity, or an availability claim.
- Keep video decorative and muted, use native HLS when available, retain the dark fallback, and honor reduced-motion preferences.
- Keep the existing route and React section architecture; do not add a parallel landing-page route.
- Keep existing smooth anchor scrolling and `PageTransition`; no new route or scroll dependency is needed.
- Do not add `tailwindcss-animate`: the requested motion is covered by the specified CSS keyframes, Framer Motion, and GSAP, so the plugin would be unused.

## File Map

- `tokens.css`, `src/index.css`: dark semantic colors, Tailwind v4 theme mappings, fonts, focus styles, responsive and reduced-motion rules.
- `index.html`, `src/main.tsx`: document metadata and font loading.
- `src/components/HlsBackgroundVideo.tsx`: reusable muted HLS video with cleanup and native playback fallback.
- `src/components/LoadingScreen.tsx`, `src/components/Hero.tsx`, `src/components/Navbar.tsx`: loading sequence, hero, and floating pill navigation.
- `src/components/Projects.tsx`: four-card Selected Work grid from existing project records.
- `src/components/ProjectItem.tsx`: delete after replacing the only caller, `Projects.tsx`.
- `src/components/Explorations.tsx`: photography cards and desktop-only pinned parallax.
- `src/components/About.tsx`, `Experience.tsx`, `Skills.tsx`, `Contact.tsx`, `Footer.tsx`: restyled existing content, contact video, and marquee.
- `src/pages/HomePage.tsx`: section order and Explorations placement while retaining current SwarmReveal wrappers.
- `src/components/SwarmReveal.tsx`: touch only if existing theme variable names need a minimal compatibility adjustment.
- `package.json`, `package-lock.json`: add the two requested runtime packages.

### Task 1: Install motion/video dependencies and apply the dark token system

**Files:**
- Modify: `package.json`, `package-lock.json`
- Modify: `tokens.css`, `src/index.css`
- Modify: `index.html`, `src/main.tsx`

- [ ] Add the required runtime packages: `gsap` and `hls.js`.
- [ ] Replace warm token values with the reference dark values (`--bg: 0 0% 4%`, `--surface: 0 0% 8%`, `--text: 0 0% 96%`, `--muted: 0 0% 53%`, `--stroke: 0 0% 12%`) and the blue accent gradient.
- [ ] Keep the existing Tailwind v4 `@theme` mapping and add the semantic `bg`, `surface`, `text-primary`, `muted`, and `stroke` colors; map legacy `paper`/`ink` variables to dark surface/text values so SwarmReveal and existing component classes continue to resolve during restyling.
- [ ] Load Inter 300–700 and Instrument Serif italic 400; remove the unused warm-theme font imports and update title description/theme-color metadata without changing the owner's identity.
- [ ] Add the reference keyframes (`scroll-down`, `role-fade-in`, `gradient-shift`) and retain keyboard focus and reduced-motion CSS behavior.

Run: `npm run lint`
Expected: exit code 0.

### Task 2: Build the intro, hero video, and floating navigation

**Files:**
- Create: `src/components/HlsBackgroundVideo.tsx`
- Modify: `src/components/LoadingScreen.tsx`, `src/components/Hero.tsx`, `src/components/Navbar.tsx`

- [ ] Implement `HlsBackgroundVideo` with props `{ className?: string; flipped?: boolean }`; use hls.js when `Hls.isSupported()`, native HLS when `video.canPlayType('application/vnd.apple.mpegurl')` returns a value, and destroy the HLS instance and listeners on unmount.
- [ ] Use the supplied Mux stream in Hero and provide a dark surface/overlay fallback if playback is unsupported or fails. Keep video muted, looping, inline, and decorative.
- [ ] Update LoadingScreen with the MURGUY brand label, cycling Design/Create/Inspire words, a 000–100 counter driven by `requestAnimationFrame` over 2700 ms, an accent progress line, then a 400 ms delay before `onComplete`; shorten the intro for reduced-motion users.
- [ ] Restyle Hero with the real name, source biography, and existing CV/contact destinations over the supplied HLS stream `https://stream.mux.com/Aa02T7oM1wH5Mk5EEVDYhbZ1ChcdhRsS2m1NYyx4Ua1g.m3u8`; add the dark overlay and bottom fade. Cycle the sourced labels `Full-stack Software Developer`, `Research Assistant`, `Student Teaching Assistant`, and `Frontend Developer Intern` every 2 seconds.
- [ ] Use Framer Motion for hero entrance and viewport reveals; do not invent additional role credentials.
- [ ] Restyle Navbar as a centered pill with Home, Work, Experience, Skills, CV, and Say hi links; keep mobile navigation keyboard-accessible and preserve active-section behavior.

Run: `npm run lint`
Expected: exit code 0.

### Task 3: Convert Selected Work and add the photography gallery

**Files:**
- Modify: `src/components/Projects.tsx`
- Delete: `src/components/ProjectItem.tsx`
- Create: `src/components/Explorations.tsx`
- Modify: `src/pages/HomePage.tsx`
- Preserve and commit: `src/App.tsx`, `src/components/SwarmReveal.tsx` (existing user work required by wrappers)

- [ ] Replace the selected-project tabs with a responsive 7/5, 5/7 bento grid sourced by the four project IDs listed in Global Constraints; render existing titles, descriptions, thumbnails when available, and real destination links. For `miniweather` and `coastal-early-warning`, which have no thumbnail in source data, use a CSS-only dark accent treatment rather than a fabricated screenshot.
- [ ] Add the card image scale, subtle halftone overlay, dark hover scrim, and accessible gradient-border project label.
- [ ] Build Explorations from the four photography project IDs in Global Constraints, using their imported local thumbnails and existing titles/links; open an accessible lightbox on click and close it on Escape or the close button.
- [ ] Animate the gallery's two columns with GSAP ScrollTrigger on desktop, clean up the GSAP context on unmount, and render an ordinary grid on mobile or when reduced motion is enabled.
- [ ] Place Explorations after Skills and before Contact; retain the current SwarmReveal wrapping for all page sections.

Run: `npm run lint`
Expected: exit code 0.

### Task 4: Restyle the remaining real profile and contact sections

**Files:**
- Modify: `src/components/About.tsx`, `src/components/Experience.tsx`, `src/components/Skills.tsx`
- Modify: `src/components/Contact.tsx`, `src/components/Footer.tsx`

- [ ] Replace warm-paper classes with dark surfaces, muted text, thin strokes, and the blue accent while keeping all sourced biography, experience, education, certification, and skill data.
- [ ] Add the same HLS video behind Contact with the requested vertical flip and stronger dark overlay; reuse `HlsBackgroundVideo` rather than duplicating setup.
- [ ] Add the GSAP marquee `BUILDING THE FUTURE • ` repeated 10 times, set `ease: 'none'`, `repeat: -1`, and `duration: 40`, then revert its timeline on unmount.
- [ ] Keep actual email, phone, CV, and social destinations; omit the unsupported green availability status.

Run: `npm run lint`
Expected: exit code 0.

### Task 5: Integrate and verify responsive, motion, and playback behavior

**Files:**
- Modify only if needed: `src/components/SwarmReveal.tsx`, `src/pages/HomePage.tsx`, `src/index.css`

- [ ] Confirm SwarmReveal still observes and reveals the new section elements; adjust only its color-variable mapping or target selectors if the dark class changes require it.
- [ ] Confirm the pinned gallery is disabled for mobile and reduced-motion settings, and all photo content remains available in normal flow.
- [ ] Confirm HLS playback cleanup and fallback behavior, working section anchors, valid external links, focus visibility, and no horizontal overflow at narrow widths.
- [ ] Run `npm run lint` and `npm run build`.
- [ ] Manually inspect the homepage at mobile and desktop widths, with reduced motion enabled and with video playback unavailable.

**Expected:** lint and production build exit with code 0; the page stays legible and navigable without video or decorative motion.
