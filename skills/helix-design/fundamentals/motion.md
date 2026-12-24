# Motion fundamentals

Labels: [S] sourced (T004/T005/T007/T008), [I] inference/house judgment. Spring theory is thinly sourced (T007).

## Budget first
- Pick one orchestrated moment (page load or key transition) and make small state feedback elsewhere. Fade-up on every section and animation soup are sourced tells (T004 [S]).
- Durations: micro feedback 100-200ms, standard transitions 200-300ms, large layout or page moves 300-500ms. Over 600ms for routine actions reads as slow (T004 lists 600ms as a tell [S]; bands are [I]).
- Animate `transform` and `opacity` only; avoid animating layout properties. [S via T004]
- Stagger 30-80ms between items, total sequence under 600ms. [I]

## Easing tokens
- Define 3-4 named curves and reuse them; one curve family per product (T007 [I]):
  - `--ease-out: cubic-bezier(0.22, 1, 0.36, 1)` entrances
  - `--ease-in: cubic-bezier(0.64, 0, 0.78, 0)` exits
  - `--ease-in-out: cubic-bezier(0.65, 0, 0.35, 1)` on-screen moves
- cubic-bezier x values stay in [0,1]; y outside [0,1] makes overshoot (MDN, T007 [S]).
- Distance sets time: longer travel gets longer duration, with ease-out for things arriving, ease-in for leaving. (Disney slow-in/slow-out and timing, T005 [S, mapping I]).

## Springs and linear()
- Bezier cannot make a spring. `linear()` takes a list of points and can overshoot (MDN, Chrome docs, T007 [S]). Josh Comeau reports 11 points look robotic and about 50 look convincing (T007 [S, secondary]).
- Use 1-2 springs maximum, on components that earn it (toggles, drawers, drag release). Generate with the Linear Easing Generator (T007 [S]).
- Fallback: declare the cubic-bezier first, then the `linear()` line; browsers without support keep the first: `transition-timing-function: var(--ease-out); transition-timing-function: linear(...)`, or gate with `@supports (transition-timing-function: linear(0, 1))`. Support is around 88% to Baseline-wide (T007 [S]).
- Fixed duration means no endless oscillation, and interrupted springs rebound abruptly versus JS springs (T007 [S, secondary]); for draggable things use a JS spring.
- Overshoot suits playful brands only. [I]

## Native first
- CSS scroll-driven animations (`animation-timeline: scroll()/view()`, `animation-range`) replace scroll listeners. About 90% support, Baseline 2026 "newly available"; Firefox needs a nonzero duration (1ms) (T007 [S]). Wrap in `@supports (animation-timeline: view())` and show the static end state otherwise.
- View Transitions: same-document about 93%; cross-document support not verified (T007 [S]). Use `@view-transition { navigation: auto; }` as enhancement only.
- Reach for GSAP/Lenis only for what CSS cannot do (T005 [S]). Avoid scroll-jacking: it harms accessibility and SEO (T005 [S]).

## Reduced motion (floor)
- `@media (prefers-reduced-motion: reduce)`: remove parallax, scroll-linked movement, autoplay loops and large translations; keep opacity fades under 150ms or instant state changes. [I]
- Every motion that conveys meaning needs a non-motion equivalent.
- Shaders and canvas: static poster image fallback, pause offscreen, test on low-end devices (abeto, T008 [S]).

## When to break the rules
- Immersive and award-style pages may run long, choreographed sequences; the budget, reduced-motion path and performance cap still apply (T005 [S]).
- Brutalist work often uses almost no motion or abrupt cuts: valid, and a sound way to avoid slop. [I]

## Failure modes
- Bounce/elastic easing on all elements.
- Entrance animation that blocks reading or the first interaction.
- Different durations and curves per component.
- Motion that fires on every scroll, replaying on revisit.
- No fallback: content stays at `opacity: 0` when the timeline is unsupported.
