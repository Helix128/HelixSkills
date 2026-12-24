# Color fundamentals (OKLCH)

Labels: [S] sourced (T005/T007), [I] inference/house judgment. Palette tools are convergence engines (T007 [S]); treat their output as a draft.

## Why OKLCH
- `oklch(L C H)`: L is perceived lightness 0-1, C chroma (about 0.4 is the top per T005 [S]; "above 0.25 is rare in UI" is [I]), H hue in degrees (red near 29, unlike hsl). Baseline since May 2023, about 95% support (MDN, caniuse via T005/T007 [S]).
- Equal L steps look about equally light across hues, so contrast is planned by L, not guessed. [I]
- Derive variants with relative color: `oklch(from var(--c) calc(l + 0.15) c h)`, and mix with `color-mix(in oklch, ...)` (MDN [S]). Mixing in sRGB goes muddy (MDN [S]).

## Few variables
Define the palette from about 4 inputs and derive the rest: [I]
1. Neutral hue H0 and a tiny neutral chroma (0.005-0.02). Neutrals tinted toward the brand hue read as intentional.
2. One primary hue H1 and chroma C1.
3. An optional accent hue (analogous, +/-30-60deg, or a deliberate complement) used on at most 1-2 things per view.
4. Lightness ladder shared by all hues.

## Role scale
- Use a 12-step role scale: app bg, subtle bg, component bg, hover, pressed, subtle border, border, strong border/focus, solid, solid hover, low-contrast text, high-contrast text (Radix model, T007 [S]).
- Ladder example for light mode: L = 0.99, 0.97, 0.94, 0.91, 0.88, 0.84, 0.78, 0.68, 0.58, 0.54, 0.45, 0.25. Dark mode mirrors with its own checked steps. [I]
- Counts: 1 dominant color, 1 neutral family, 1 sharp accent (3-5 hues total including neutrals); a leaked v0 prompt states similar numbers (T006 [S]).

## Contrast
- WCAG 2 is the legal standard: 4.5:1 body, 3:1 large text and UI parts. Stripe's scale puts steps "at least five levels apart" to guarantee pass (T006 [S]).
- APCA (Lc 75 minimum, Lc 90 preferred for body, per its author) is advisory only, since it is not adopted (T005 [S]). Check with Leonardo or APCA tools (T007 [S]).
- Do not put grey text on colored backgrounds; tint the text from the background hue instead (Refactoring UI idea, restated [S]).
- Never use color as the only signal (state, error, selected); add icon, text or shape. [I]

## Gamut and fallbacks
- Provide an sRGB fallback line before any wide-gamut value: `color: #1a4; color: oklch(...)`; use `@supports (color: oklch(0 0 0))` for blocks. [I]
- High chroma beyond sRGB gets clipped on old displays; keep UI chroma at 0.04-0.20, save larger for one accent. [I]

## Theming
- `light-dark()` and `color-scheme` for dual themes (Kravets, T008 [S]); define role tokens once and swap values, not components.
- Test dark mode separately; do not just invert L.

## Palette from the subject
- Derive hues from the subject (material, place, product photograph) rather than a mood word. Indigo-purple gradients, cream plus terracotta, and near-black plus acid-green are all sourced tells (T004, T006 [S]).
- Pure #000 and #fff are contested (T006 [S]); use them only as a deliberate brutalist or print-like choice.

## When to break the rules
- Brutalist, Memphis, Y2K, Constructivist work may run 2-3 flat saturated colors with hard edges; keep text contrast passing (NN/g neobrutalism, T004 [S]).
- Data-viz needs its own categorical set with equal L and distinct H, plus patterns for color-blind safety. [I]

## Failure modes
- Gradient text or hero gradients as the sole identity.
- Palette made of 9 steps of one hue with no neutral.
- Accent color used on everything, so nothing is accented.
- Passing ratio on swatches but failing on real text sizes, hover, disabled and focus states.
