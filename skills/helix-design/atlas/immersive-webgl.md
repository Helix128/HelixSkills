# Atlas: immersive-webgl

Axis: WebGL/3D storytelling studios. Spectacle is a genre; the skill must make it earn its cost.
Labels: [S] sourced, [U] unverified, [I] inference. No studio visuals were screenshot-verified.

## When to use
- One story or product benefits from depth, material or interaction that static layout cannot show (luxury, launch, portfolio of a studio).
- A team with 3D plus dev skills exists. [I, T002 pattern: design and code in one team]
## When not to use
- Content, commerce, docs, forms, anything where a static page suffices. Immersive Garden and T002 say avoid heavy WebGL where static is enough. [S]
- Awwwards/FWA showpieces are often heavy, hard to maintain and accessibility-poor; copying them yields "awards-bait", itself a template look. [S, T002/T008]

## References
1. abeto (Igloo Inc case, Awwwards). [S]
   - Take: grey mockups then untextured previs before art; a procedural crystal per project "so projects don't look too similar"; testing on low-end devices.
   - Do not copy: all-WebGL UI (text selection, a11y, SEO costs). [I]
2. Zajno (Codrops, Awwwards). [S]
   - Take: mood boards from concrete metaphors; motion considered from the start; a version without scroll control was dropped after testing; scene activation sequenced for performance.
   - Do not copy: an always-3D hero or template-like pacing. [I]
3. Obys / Unseen / Lusion / Bruno Simon. [S, partial]
   - Obys: grid and type literacy before rule-breaking; story first. Skip the physics-preloader trope; Obys's AI asset extension conflicts with a no-AI aim. [S]
   - Unseen: tactile miniature 3D worlds, sound, game mechanics. Do not copy the lowercase playful prompts as a formula. [S/I]
   - Bruno Simon: personality as product, quality settings, keyboard/mouse/gamepad/mobile input. Not for non-developer roles. [S]

## Core rules
1. Name the system, then the metaphor, then the performance budget (T008 cross-source pattern). [I from S]
2. Previs first: grey boxes and untextured motion before any art. [S, abeto]
3. Use OGL (~29 kB minzipped) for a single shader background; Three.js only for a real scene. [S size, choice = I]
4. Perf budget (set before building; numbers are skill defaults, not sourced): LCP image or poster visible with no WebGL; WebGL lazy-loaded after first paint; quality tiers with low-end fallback (Bruno's quality settings are the precedent). [I; sourced precedent only]
5. Duties: HTML text and nav stay real DOM; honor prefers-reduced-motion with a static or reduced path; ship a static poster fallback when WebGL is unavailable; keep keyboard focus and screen-reader order. [S principle T005/T007; specifics I]
6. Prefer CSS scroll-driven animation / View Transitions first; GSAP/Lenis only where CSS cannot (needs @supports; ~90% support). [S, T005/T007]
7. Procedural variation to avoid sameness across scenes (abeto). [S]

## Failure modes
- Awards template: preloader, custom cursor, smooth scroll, big type, 3D hero by default. [S/I, T002]
- Effect without story: shader added because it is available; reads as stock glassy blobs. AI tell. [I]
- No fallback: blank page on weak GPU, no reduced-motion path. [I, a floor violation]
- Scroll-jacking: motion that fights input; Zajno dropped an early version without scroll control after testing [S]; linking that to scroll-jacking is [I].
- Text trapped in canvas: unselectable, unindexable, inaccessible. [I]
