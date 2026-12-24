# Imagery fundamentals

Labels: [S] sourced, [I] inference. CONFIDENCE LOW: sources are thin (T007 had one agency blog plus snippets it did not open; no sources on grain or 3D). Most of this file is house judgment. Treat as a starting method, not a rulebook.

## Imagery brief before images
Write three short headings first (Newfangled style guide, secondary agency source, T007 [S]):
1. Content: what is shown, what is banned (faces, logos, identifiable places, software UIs, cliches), what to crop to hint at an idea.
2. Aesthetic: color, texture, light, image type, treatment (e.g. duotone, grain, flat), applied the same way across the set.
3. Layout: where images sit in the grid, which ratios, which spans.
Keep the brief to 6-10 lines and reuse it on every page. [I]

## Source hierarchy [I]
1. Real subject photography, product shots, or documents made for the project.
2. Licensed editorial or archive images that fit the brief.
3. Constructed graphics: type, geometry, diagrams, data with real values.
4. Stock only if it passes the banned list. Generic stock people and handshake scenes fail the "human hand beats stock" principle (T006 [S]).
Swiss practice prefers objective photography over illustration (T004 [S]). Do not use AI-generated imagery for a no-AI brief; note that Obys admits to extending visuals with AI (T008, vendor-presented [S]).

## Art direction rules [I]
- One image language per project: pick a light direction, color temperature, and crop style, then keep them.
- Crop with intent: off-center, tight, or bleed (Brodovitch, T004 [S]). Subject should not sit dead-center in every frame.
- 1-2 images per view in editorial layouts (T004 [S]); a gallery is a different mode and needs its own pacing.
- Contrast in scale: pair one large image with one small detail instead of equal tiles.
- Treatments (duotone, grain, halftone) must be applied by script or CSS to the whole set, never to a random few.
- Captions and alt text are part of the design; write them in the brand voice.

## Technical floor
- Always set `width`/`height` or `aspect-ratio` to avoid layout shift; `object-fit: cover` plus `object-position` to hold the focal point per ratio. [I]
- `srcset` + `sizes`, AVIF/WebP with a JPEG fallback via `<picture>`; lazy-load below the fold, eager and `fetchpriority="high"` for the hero image. [I]
- Budget about 150-300 KB per hero at its largest breakpoint, under 100 KB for in-flow images. [I]
- Meaningful images get descriptive alt; decorative ones get `alt=""`. Text over images needs a checked contrast scrim or solid block.
- Grain: an SVG `feTurbulence` fractalNoise layer works (MDN, T005 [S]), but keep it subtle (3-8% opacity) and static under reduced motion. [I]

## When to break the rules
- Brutalist and Memphis work may use raw, low-fi, clashing images; keep the set coherent in its roughness.
- Immersive pages may substitute WebGL for photography; keep a static poster fallback.
- Typographic sites may use no images at all, and that is a legitimate choice.

## Failure modes
- Abstract gradient blobs or mesh backgrounds as universal hero art.
- Stock people looking at laptops.
- Mixed styles on one page: flat vector next to photo next to 3D.
- Decorative images that do not explain or evoke the subject.
- Hero 4 MB PNG; images with no reserved space.
- Icons (emoji, rockets) standing in for imagery (T004 tells [S]).
