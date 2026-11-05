# Dark Portfolio Landing Page Design

## Goal

Restyle the existing portfolio as a dark, cinematic single-page landing page while keeping Dhimas Nurhanindya Putra's real identity, work, experience, skills, résumé, and contact details. Use the supplied reference for visual direction and motion, not its fictional copy.

## Project Context

The app is a Vite, React, TypeScript, and Tailwind CSS 4 portfolio with Framer Motion and React Router. Its homepage already renders Hero, About, Experience, Projects, Skills, and Contact sections from local portfolio data. Existing user changes add `SwarmReveal` around those sections and the footer; the redesign keeps that integration. GSAP and hls.js are not currently installed.

## Experience

Replace the current warm notebook palette with the reference's near-black background, restrained blue accent gradient, Inter body text, and italic Instrument Serif display text. Keep the existing SwarmReveal animation and wrappers, but adapt their canvas colors to the dark theme. A centered pill navbar links to Home, Work, Experience, Skills, and the existing résumé, with a contact CTA. The loading screen counts from 000 to 100 and exits automatically; the hero reveals the owner's name, real biography, role, résumé link, and contact CTA over a muted HLS video with dark fallback styling.

The main content maps to existing data:

- **Selected work:** a four-card bento grid built from featured development projects, including Miniweather, Coastal Disaster Early Warning System, Mealify, and Kabar Pusri.
- **Experience and profile:** keep the real biography, career timeline, education, certification, and skills, with visual hierarchy adapted to the dark theme.
- **Explorations:** a pinned parallax gallery using existing photography projects and their local images, such as Nyangkringan Berqurban, Mother's Day, Nglolang Beach, and Lembah Manah.
- **Contact and footer:** keep the existing real email, social links, and résumé destination. A restrained marquee may use the reference's generic portfolio phrase.

Journal entries and numeric stats are omitted because the project has no source data for them. No fictional availability status or demo identity is added.

## Implementation Boundaries

Restyle and reuse existing page components and project data. Add only the Explorations component needed for the photo gallery. Update the global design tokens, typography, and document metadata for the dark theme. Add GSAP with ScrollTrigger for the pinned gallery and marquee, and hls.js for the supplied HLS background; Framer Motion remains responsible for component and viewport reveals. Keep user-added `SwarmReveal` wrappers and provide compatible dark palette tokens.

The background video is decorative, muted, and uses `playsInline`. Use hls.js when supported and native HLS otherwise. If neither works or the stream fails, the dark background and overlay remain legible. Stop or shorten decorative movement for `prefers-reduced-motion`; keep keyboard focus visible and ensure the parallax content remains available without motion.

## Responsive Behavior

The navbar, bento cards, timeline, and gallery adapt to small screens without horizontal overflow. The photo gallery becomes a normal-flow grid on mobile or when reduced motion is enabled; desktop uses the pinned scroll presentation. Text and controls retain readable contrast and touch targets.

## Verification

After implementation, run the project's lint and production build commands. Check the homepage at mobile and desktop widths, confirm the HLS fallback and résumé/contact links, and inspect reduced-motion behavior. Do not change or discard the existing uncommitted `App`, `LoadingScreen`, `HomePage`, `.codex`, or `SwarmReveal` work as part of this design step.
