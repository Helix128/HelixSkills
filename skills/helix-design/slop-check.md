# slop-check.md - AI-tell post-check

Last reviewed: 2026-12-15. Run AFTER the design is built. Never use as a pre-generation ban list.

## How to read this file

- POST-CHECK ONLY. Blacklists go stale: Anthropic reported the model jumped to Space Grotesk once told to avoid Inter, and the official skill now lists cream plus terracotta, the old "anti-slop" look, as a tell. Banning feeds the swap. Choose from the brief and the seed; use this list to audit.
- Slop is frequency, not form. A hairline-ruled broadsheet with zero radius, a Swiss grid, a serif headline: all classic, all on some AI-tell list. Ask "was this choice made for this brief, or is it what I'd produce for any similar page?" If you can state the reason in one sentence tied to the brief, it is not a tell.
- One tell is usually fine. Clusters count (purple + Inter + centered hero + three cards).
- The brief's own words win over this list.
- Evidence labels follow the canonical legend in [SKILL.md](SKILL.md) (Evidence note); here [S] = two or more independent lists, [S1] = one list, [I] = our judgment. No list has measured frequency; all are practitioner opinion.

## Tells, with antidote

| # | Tell | Antidote | Ev |
|---|---|---|---|
| 1 | Inter, Roboto, Arial or system font left unchosen | Pick type for a written reason; display voice plus workhorse, two families max | S |
| 2 | Indigo-to-purple gradients | Derive palette from the subject | S |
| 3 | Cream ground, terracotta accent, serif headline | Choose ground and accent from the brief, not from the last anti-slop look | S |
| 4 | Near-black with one acid-green, neon or cyan accent; glows | Try mid-tone or light grounds; remove glow; tint neutrals | S |
| 5 | Three equal rounded cards (icon, heading, text) | Vary spans, use rows, lists or one large item | S |
| 6 | Centered hero: headline, subtitle, two buttons | Left-aligned or split hero; one dominant action | S |
| 7 | Backdrop-blur glass panels everywhere | Zero or one purposeful frosted layer | S |
| 8 | Emoji or interchangeable thin-line icons; icon over every heading | One icon set and stroke weight, or no icons | S |
| 9 | Cards wrapping everything, cards inside cards | Group by space, alignment and rules | S |
| 10 | Same radius and soft shadow on every element | Radius and shadow only for real elevation; vary by role | S |
| 11 | Big-number stat row ("3.2x faster, 47%, 12k+") | Real figures with context, or cut | S |
| 12 | Gradient text on headings | Solid color; emphasize with weight or size | S |
| 13 | Tracked ALL-CAPS eyebrows, "A · B · C" meta strings, arrow on every link | Drop the eyebrow; plain labels; arrows only for direction | S |
| 14 | Title Case everywhere | Sentence case; caps for short labels only | S1 |
| 15 | One-sided colored border callout | Full outline, tint, or nothing | S |
| 16 | Same padding in every section | Spacing scale with distinct group and section steps | S |
| 17 | Decorative sparklines, default chart styling | Label real data; direct labels; remove chart chrome | S |
| 18 | Fade-up on every section, bounce easing, slow routine animation | One orchestrated entrance; 100-300 ms; one easing family | S |
| 19 | Pure #000 on #fff | Tinted neutrals (see conflict below) | S |
| 20 | Weightless copy: "Build faster. Ship smarter.", "empower, unlock", Lorem ipsum, Jane Doe | Specific headlines, verb-plus-object buttons, real or no testimonials | S |
| 21 | Every button primary; missing hover, empty or error states | One primary per area; design every state | S |
| 22 | Same-hue kit palettes (Tailwind 500s, one-click generator output) | Dominant color plus one sharp accent from the subject | S1 |
| 23 | One accented word in a headline | Treat the whole line or none | S1 |
| 24 | Next-favorite swap (Space Grotesk, Instrument Serif-style picks) | Seeded draw from axes, not a favorites list | S1 |
| 25 | Saturated bases used by default: neobrutalism, Corporate Memphis, shadcn look | Fine if the brief earns it; state why | I |
| 26 | Hero with no owned asset: nothing in the page only this product could show | Name one product primitive, numeral, material or rule and build the first viewport around it | I |

Conflict, unresolved: pixelslop and wystack say tint your blacks; the official skill lists tinted near-black (#0B0B0B/#111) as template chrome. Judge by deliberateness and the rest of the cluster.

## Scoring

Count tells that were not justified in the plan. 0-1 clean, 2-3 mild, 4-6 sloppy, 7+ terminal (pixelslop bands). Sloppy or worse: fix the top three by layout impact, rebuild, recount. Maximum 3 rounds.

## Convergence check (across runs)

Goal: detect the model re-converging on one look across projects. Reads `.helix/recent-bases.txt` (the single history file, columns defined in [axes.md](axes.md)); no stored history means skip, and say so.

1. Collect for the build in progress (the line is appended to the file only after the user accepts the design, so the check at step 6 runs on these in-progress values), as the one widened line in `.helix/recent-bases.txt` (axes.md): the axes.md names `base`, `material`, `culture`, `type`, `color-logic`, `layout`, `motion`, the OKLCH anchors (L, C, hue of ground and accent), plus a short first-viewport description (what sits where, which is largest, alignment).
2. Compare the new build to the last N=5 entries on six dimensions: five axes.md axes, `base`, `type`, `color-logic` (accent hue within 30 degrees counts as same), `layout`, `material`, plus one addition that is not an axes.md axis, `first-viewport composition` (from the first-viewport column).
3. Score each prior entry by axes matched out of six. Use the raw count; no weighting.
4. Threshold (our default, untuned): HIT if any prior entry matches 4 or more of 6, or 3 or more entries each match 3 or more. If screenshots exist, also HIT on near-duplicate first viewports (same block order and alignment) regardless of the axis count.
5. On a HIT: keep the brief's explicit demands, then redraw the unresolved axes with a new seed, excluding the matched values. Rebuild the first viewport, not just tokens. Re-run the check once; if it hits again, report it to the user instead of looping.
6. Log the outcome and the final values. A repeat that the brief demanded (a client brand) is not a hit; note it as `brief-forced` in your report (the history line has no outcome column, so do not add one).
7. Revisit N and the threshold after the first 20 logged builds; they have no source behind them.
