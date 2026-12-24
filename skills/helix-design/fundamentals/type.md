# Type fundamentals

Labels: [S] sourced in research artifacts (T004/T005/T007/T008), [I] inference or house judgment. Font picks are low confidence: specimen pages were never opened (T007).

## Order of decisions
1. Choose the body face first, then derive everything else from it (Brown, T008 [S]).
2. Then one display voice that differs from the body by category (serif vs grotesque, etc.), and write one sentence saying why. [I]
3. Only then sizes, leading, weights.

## Measure
- Single column: 45-75 characters per line, about 66 as the target (Bringhurst via webtypography.net, T004 [S]). CSS: `max-width: 66ch` on the text block, not on the section.
- Multi-column text: 40-50 characters (T004 [S]).
- Short UI strings and captions are exempt; headlines may run wider if they stay at 6 lines or fewer. [I]

## Scale
- A modular scale is a tool, not dogma (Brown, T008 [S]). Pick a ratio between 1.125 and 1.333 for dense UI or long reads, 1.5 or more for poster-like pages. [I]
- Use 5-7 sizes total. If a size has no job (caption, body, lead, h3, h2, h1, display), delete it. [I]
- Fluid sizing: `clamp(min, preferred, max)` with a small-screen scale and a large-screen scale blended by viewport width, Utopia-style (T005 [S]). Always keep a rem term in the preferred value so browser zoom still scales text. [I]
- Body floor 16px (1rem) on screen. Do not go below 12px for anything readable. [I]

## Leading and rhythm [I]
- Body 1.45-1.65 unitless. Headlines 1.0-1.2. All-caps small labels 1.2-1.4 with 0.04-0.10em tracking.
- Leading falls as size grows; tracking goes negative (about -0.01 to -0.03em) only on display sizes.
- Pick a baseline unit (4px or 8px) and make line-heights multiples where cheap; do not chase perfection on responsive pages.

## Hierarchy
- Build hierarchy with size, weight, position and color value, in that order of cost. Two levers per step is usually enough. [I]
- Use 2 weights in body UI, up to 3 in editorial. Variable fonts: set `font-weight`, `font-stretch`, `font-optical-sizing: auto` rather than `font-variation-settings`; add `font-synthesis: none` (MDN via T005 [S]).

## Web details
- `text-wrap: balance` on headings and captions (works for short blocks, about 6 lines or fewer in Chromium); `text-wrap: pretty` on body. Both are safe enhancements, no fallback needed (T007 [S]).
- Tabular numbers (`font-variant-numeric: tabular-nums`) in tables, prices and counters. [I]
- Load at most 2 families and 2-3 files; subset by script. CJK or large scripts can cost 5-10 MB per weight (Porsche, T006 [S]), so give them a system fallback.
- `font-display: swap` plus a metric-matched fallback (`size-adjust`) to limit layout shift. [I]

## Picking faces (low confidence)
- Typewolf marks as body-friendly: DM Sans, Work Sans, Libre Franklin, Karla, Chivo, IBM Plex Sans, Spectral, Lora, Fraunces (T007 [S], list only).
- Inter and Space Grotesk are the known convergence points (T004 [S]). Avoid them as an unexamined default; using them with a stated reason is fine.
- Any list here becomes a default if copied. Pick from the brief, check the specimen and license on the foundry page before shipping (T005 [S]).

## When to break the rules
- Display type may break measure, leading and the scale: giant type, tight tracking, overlapping lines. Body text may not.
- Swiss and editorial work gets by with one family; brutalist work may use mono or system fonts as the whole voice. Rules of contrast still apply.

## Failure modes
- Five sizes within 2px of each other: no hierarchy.
- Light grey body on white, or thin weights below 18px.
- Centered paragraphs over 3 lines.
- Faux bold/italic from missing files.
- Same display face used for headlines, buttons, and labels, flattening roles.
