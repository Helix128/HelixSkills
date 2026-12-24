# Grid and layout fundamentals

Labels: [S] sourced (T004/T005/T008), [I] inference/house judgment.

## Declare the system
- Write the module before the first section: column count, gutter, margins, and the spacing scale. Swiss work treats the grid as the structure for information, and the solution "should emerge from the content" (Keller, T004 [S]).
- Default: 12 columns on desktop, 4-6 on mobile, gutter 16-32px, side margin fluid with `clamp()`. [I]
- Spacing scale: 4/8/12/16/24/32/48/72/112/160 or similar, 8-10 steps. Name a group step (between related items, 8-24px) and a section step (64-160px) and keep them clearly different. Uniform padding everywhere is a sourced tell (T004 [S]).

## Intrinsic layout, not breakpoints first
- Start from content: `grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr))`, flex-wrap, `clamp()` widths (Simmons intrinsic design, T008 [S]).
- Container queries (`container-type: inline-size`, `@container`) for components that live in different widths. About 96% support (T007 [S]); no fallback beyond a sensible single-column default.
- Subgrid to align inner content (card titles, prices) across siblings. About 95% support (T007 [S]); fallback is plain grid with fixed row heights. [I]
- Use 2-3 page breakpoints at most, set where the content breaks, not at device widths. [I]

## Asymmetry and tension
- Flush-left, ragged-right text and asymmetric balance are core Swiss rules (T004 [S]).
- Plan overlaps on purpose: let one element cross a column line or bleed to the edge, and keep the rest strictly aligned. The break reads only against a strict ground (Obys, T008 [S]).
- Vary column spans between sections (7/5, 4/8, full bleed). Three equal cards in a row is the layout tell (T004 [S]).

## Whitespace
- Treat empty space as an element with a size you chose, not leftover (Brodovitch "sacred white space", ma; T004 [S]). Start with too much and remove (Refactoring UI idea, restated [S]).
- Alternate dense and calm sections to build pacing; a scroll is a sequence of spreads (T004, T008 [S]).

## Grouping without boxes
- Group using proximity, alignment, a rule, or a background shift before using borders and cards. Cards inside cards is a tell (T004 [S]).
- Radius: pick one or two values for the whole product, and zero is a valid choice. Shadows only for real elevation. [I]

## Alignment checks [I]
- Every element lands on a column edge or a named exception.
- Optical alignment: pull large type left by a small amount so its edge reads flush.
- Check 3 widths (about 360, 768, 1440 px) and one very wide (2000+) with a max content width, typically 1100-1440px.

## When to break the rules
- Brutalist and Y2K work may use visible, irregular structure; keep reading order and focus order logical anyway.
- Immersive pages may use full-viewport canvases; keep an HTML layout beneath for fallbacks.
- Data-heavy tools: prefer dense, even rhythm over editorial variety.

## Failure modes
- Centered hero stack, three cards, stat row, CTA band, repeated for every page.
- Grid declared and never used; every item at an arbitrary offset.
- Breakpoints for phones/tablets/desktops that mirror each other.
- Content max-width missing, producing 200-character lines on ultrawide screens.
