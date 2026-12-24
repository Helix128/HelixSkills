# floor.md - verifiable quality floor

Last reviewed: 2026-12. Support numbers are caniuse/StatCounter, Nov 2026 (T007). Re-check anything older than 6 months before relying on it.
The floor is pass/fail. It never overrides an explicit brief, but a brief that conflicts with the floor gets flagged to the user, not silently obeyed.
Labels: [S] sourced in research artifacts, [I] our judgment, [X] external standard (WCAG etc.), not in research artifacts: verify against the spec.

## 1. Accessibility (all checkable)

- [ ] Text contrast meets WCAG 2.x AA: 4.5:1 body, 3:1 large text and UI boundaries. Compute it; do not eyeball. [X] (T005 only confirms WCAG 2 is the current legal standard)
- [ ] APCA is advisory only (not adopted as a standard). Never fail a build on APCA alone. [S, T005]
- [ ] Every interactive element shows a visible focus state with 3:1 contrast against its neighbours. [X]
- [ ] Every flow works by keyboard alone; tab order follows reading order; no focus traps. [X]
- [ ] Text still works when zoomed to 200% and with the browser's default font size changed. Size in rem, not px. [X]
- [ ] `lang` is set on `<html>`; `dir` where relevant. Landmarks (`header`, `main`, `nav`) exist. [X]
- [ ] Meaning never depends on color alone (links, errors, chart series). [X]
- [ ] Images have meaningful `alt`, or `alt=""` when decorative. [X]
- [ ] Hover, focus, active, disabled, empty, loading and error states are all designed. [I]
- [ ] Touch targets are at least 24x24 CSS px (WCAG 2.5.8), 44 preferred. [X]
- [ ] Line length stays 45-75 characters for running text. [S]

## 2. Motion and prefers-reduced-motion

- [ ] Every animation, transition, parallax, autoplaying video and shader has a `prefers-reduced-motion: reduce` path. Reduce means: remove movement and large-scale effects, keep opacity or color changes if they carry meaning. [S/I]
- [ ] Animate `transform` and `opacity` only. Do not animate width, height, top, left or box-shadow. [I]
- [ ] Routine UI transitions run 100-300 ms; one orchestrated page-load moment may run longer. [I]
- [ ] One easing family per product. Ease-out for entrances, ease-in for exits, ease-in-out for moves on screen. [I]
- [ ] Overshoot (Back, spring) only when the brief is playful; cap custom curves at about 20% of transitions. [S, T007: Comeau personal-blog rule of thumb, not measured]
- [ ] Anything that moves for more than 5 seconds and starts on its own has a pause control. [X, WCAG 2.2.2]
- [ ] Nothing flashes more than 3 times per second. [X, WCAG 2.3.1]
- [ ] WebGL or shader backgrounds ship a static fallback and a reduced-motion path. [S]

```css
:root { --ease-out: cubic-bezier(.2,.7,.2,1); }
@media (prefers-reduced-motion: no-preference) {
  .enter { animation: rise 240ms var(--ease-out) both; }
}
```
Write motion inside `no-preference` so the default is still. This is easier to audit than a reset block.

## 3. Sound

- [ ] Default is silent. No audio on load. [S, browsers block it anyway]
- [ ] Sound starts only from a user gesture; handle the `play()` rejection (`NotAllowedError`) with a visible play button. [S, MDN]
- [ ] Any audio that plays automatically for over 3 seconds needs pause/stop or its own volume control (WCAG 2.2 SC 1.4.2, Level A). [S]
- [ ] A visible mute toggle exists whenever sound exists; state persists. [I]
- [ ] Sound earns its place: games, music, immersive stories, confirmations tied to a clear moment. Otherwise omit it. [I]
- [ ] Muted video may autoplay; give it `playsinline`, `muted`, and controls or a pause button. [X]

## 4. Performance

- [ ] Prefer CSS over JS for effects; prefer static over WebGL when static says the same thing. [I]
- [ ] Heavy 3D or shaders get a quality setting and a low-end fallback. [S]
- [ ] Budget fonts: at most 2 families, at most 4 files, `font-display: swap`, subset where the license allows. [I]
- [ ] Images sized with `width`/`height` or `aspect-ratio` (no layout shift), `loading="lazy"` below the fold, modern formats. [I]
- [ ] Do not ship a library for what a few lines of CSS do. [I]
- [ ] Check font and asset licenses per file before shipping. [S]

## 5. Browser support: safe vs needs fallback (date: 2026-12)

Rule of thumb [I]: 93% or more is safe as progressive enhancement (page still works without it). Under that, or "partial", use `@supports` with a fallback.

| Feature | Global | Verdict | Note |
|---|---|---|---|
| `oklch()` | 95.32% | Safe | Put an sRGB hex line before it for old engines. |
| `color-mix()` | 95.04% | Safe | Same: declare a plain color first. |
| Container queries (size) | 96.04% | Safe | |
| Subgrid | 94.74% | Safe | |
| `text-wrap: balance` | 93.94% | Safe, short blocks only | Chromium limit about 6 lines, Firefox 10. Use `pretty` for body copy. `avoid-orphans` ships nowhere. |
| View Transitions, same-document | 93.33% | Safe as enhancement | Guard with `if (document.startViewTransition)`. Cross-document: no source, treat as fallback-needed. |
| `linear()` easing | no caniuse figure | Safe with a Bezier variable (exception to the 93% rule: no caniuse figure, safe because MDN lists Baseline widely available) | MDN: Baseline since Dec 2023. Comeau measured about 88% in Oct 2025. |
| `animation-timeline: scroll()` | 90.07% | Needs `@supports` | Firefox needs a nonzero `animation-duration`. Fallback: content visible, no animation. |
| Anchor positioning | 87.95% (5.55% full, 82.4% partial) | Needs `@supports` + fallback | See contradiction below. |

Contradiction, unresolved: MDN labels anchor positioning "Baseline 2026 Newly available" (Jan 2026), while caniuse shows only 5.55% full support and 82.4% partial; Safari full only from 27. "Partial" is undefined on the caniuse page. Rule: trust the stricter source. Treat as needs-fallback until a re-check shows full support above 90%.

```css
:root { --spring: cubic-bezier(.3,1.4,.4,1); }
@supports (transition-timing-function: linear(0, 1)) {
  :root { --spring: linear(0, .6 18%, 1.08 40%, .98 70%, 1); }
}
@supports (animation-timeline: scroll()) {
  .reveal { animation: fade linear both; animation-timeline: view(); }
}
```
Fallback for anchored popovers: absolutely position against a `position: relative` parent.
