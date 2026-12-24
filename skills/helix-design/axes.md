# axes.md - seeded constraint axes

Purpose: stop every output from collapsing onto the same "good" look. Choices come from the subject first, then a seeded draw fills what the subject leaves open.

Provenance tags used below (canonical legend: Evidence note in [SKILL.md](SKILL.md); no other scheme here):
- [SRC] sourced: Oblique Strategies card-draw idea (Eno/Schmidt, 1975); "ground design in the subject" and "the brief's own words always win" (Anthropic frontend-design skill); models re-converge on one favorite without an outside push (Anthropic article on distributional convergence). Source: .hypercoop/artifacts/T004.md (variety section); unverified beyond what that artifact quotes.
- [ORIG] original inference: the axis table, the values, the procedure, the decay rule. Not tested; treat as a working hypothesis to be checked by the evals.

## The seven axes [ORIG]

Names are fixed: `base`, `material`, `culture`, `type`, `color-logic`, `layout`, `motion`. Other files must use exactly these.

### base (the governing design logic)
- swiss: declared grid, flush-left, hierarchy by size and position only.
- editorial: pages paced like a magazine spread, big crops, dense then empty.
- brutalist: visible structure, raw defaults, no comfort polish.
- product-geometry: primitive shapes and systematic components, function first.
- immersive-webgl: one continuous scene or world carries the content.
- craft-restraint: few elements, honest detail, "less, but better".
- constructivist: diagonals, wedges, heavy blocks, a poster's urgency. (no atlas card yet: fall back to fundamentals)
- data-first: the chart or table is the hero; decoration removed. (no atlas card yet: fall back to fundamentals)

Values equal atlas card file names (`atlas/<base>.md`) where a card exists.

### material (what the surface pretends to be)
- paper: matte stock, fibers, ink bleed, soft edges.
- newsprint: coarse halftone, grey stock, tight columns.
- concrete: flat grey, hard edges, visible joints.
- terrazzo-laminate: speckled flat planes, rounded corners.
- chrome-plastic: glossy, reflective, injection-molded.
- phosphor-screen: emissive glow on dark, scanline or pixel grain.
- ceramic: glazed, slightly uneven, one tactile color.
- woven-textile: thread grid, repeat pattern, soft tonal shifts.

### culture (typographic and visual tradition borrowed from)
- swiss-grotesk: Zurich/Basel poster tradition.
- dutch-grid: modular, systematic, municipal-signage clarity.
- japanese-ma: negative space as content, vertical rhythm.
- soviet-constructivist: red/black wedge, photomontage.
- italian-postwar: confident product-catalog warmth.
- web1-vernacular: default links, tables, hand-made homepage feel.
- latin-american-sign-painting: hand-lettered, saturated, layered.
- scandinavian-functional: pale woods, quiet type, daylight tones.

### type (how faces are chosen)
Choose by tone, 1-3 faces total, never by habit.
- grotesk-plus-mono: neutral sans body, mono for data and labels.
- serif-display-sans-text: expressive serif headlines, plain sans reading text.
- single-family-weights: one family, hierarchy from weight and size only.
- slab-and-humanist: sturdy slab heads, warm humanist body.
- condensed-poster: tall condensed display, wide-set small text.
- system-stack-raw: system fonts on purpose, no webfonts.
- variable-expressive: one variable font animated on width or weight.

### color-logic (why these colors, not which)
- albers-relational: one ground, accents tested against it.
- primaries-on-neutral: pure primaries, black rules, white or off-white.
- natural-tints: pigment-like, low chroma, from the subject's materials.
- clash: two or three deliberately uncomfortable hues, one reconciling neutral.
- monochrome-plus-signal: one hue family plus a single alert color.
- subject-sampled: palette read from a real photo or object of the subject.
- inverted-dark: dark ground whose tint comes from the subject, not default grey.

### layout (skeleton)
- strict-modular-grid: visible module, baseline aligned.
- editorial-sequence: sections vary in density and column count.
- orthogonal-blocks: rectangles of unequal size, thick dividers.
- raw-flow: unstyled document order, wide measure.
- single-column-ma: one narrow column in a lot of air.
- full-bleed-scenes: each section is one viewport-sized composition.
- asymmetric-split: two unequal halves, content and image rarely mirrored.

### motion
- none: static; state changes only.
- single-orchestrated-moment: one load or scroll sequence, nothing else moves.
- scroll-linked-reveal: content tied to scroll position.
- hover-only-feedback: motion confined to interaction states.
- physical-easing: weight and inertia, no bounce for its own sake.
- continuous-ambient: slow loop in one element (shader, grain).
- type-in-motion: only text animates (weight, tracking, split lines).

## Picking values: derive, then seed [ORIG, rationale from SRC]

1. Write the brief first (subject, audience, one owned asset). Brief words win over any draw.
2. Derive: for each axis, list the values the subject itself argues for or against. Mark each axis `locked` (one value forced), `narrowed` (2-4 candidates left), or `open` (everything not contradicted).
3. Reject: strike values the brief contradicts, and any base in the exclusion list (below). Strike a value too if you would pick it for any similar subject; that is the fixed good-list trap.
4. Seed: pick a seed string (project name plus date). Hash it, and use it to draw one value per `narrowed` or `open` axis from what is left. Same seed gives same result, so reruns are reproducible. If no hash tool is handy, sum the character codes and use modulo the candidate count.
5. Check: read the seven results together. If two axes fight with no purpose, redraw the lower-priority one (priority: base, type, color-logic, layout, culture, material, motion). Redraw at most twice.
6. Record the final set in the project notes with the seed and which axes were locked, narrowed, open.

## Blend rule [ORIG]

- Exactly one dominant `base`.
- At most one borrowed trait from a second base (one rule or device, e.g. "diagonal blocks from constructivist", not the whole look).
- State the borrowed trait in one sentence and where it appears. If you cannot, drop it.
- Mixing more than two bases is pastiche; the output will read as costume.

## Exclusion list: recent-bases file [ORIG, motivated by SRC convergence finding]

File: `.helix/recent-bases.txt` in the user's project (create if missing). This is the single run-history file, used by both the exclusion list and the convergence check in slop-check.md. One tab-separated line per finished design, 11 columns:

`date<TAB>base<TAB>seed<TAB>material<TAB>culture<TAB>type<TAB>color-logic<TAB>layout<TAB>motion<TAB>oklch-anchors<TAB>first-viewport`

- `date` is YYYY-MM-DD. Columns 1-3 (date, base, seed) are the original format; the exclusion logic reads only these.
- `type`, `color-logic`, `layout` etc. hold the chosen axis value (a `+` joins faces in `type` if useful).
- `oklch-anchors`: `ground L C H; accent L C H`.
- `first-viewport`: one short phrase, what sits where, which element is largest, alignment (no tabs or newlines).
- Old 3-column lines stay valid; the convergence check treats their missing fields as unknown (not matched).

Read: before step 3 above, load the file and compute an exclusion band per base.
- Age in projects, newest = 1.
- Ages 1-3: excluded entirely.
- Ages 4-6: allowed only if the derivation leaves no other candidate.
- Age 7 and older: forgotten; the line may be pruned.

Append: after the design is accepted, add one full line (all 11 columns) for the dominant base. Do not log borrowed traits.

Escape hatch: if the brief locks a base that is currently excluded (e.g. a client asks for brutalist), keep it and still log it; exclusion guides the random draw only and never overrides the brief.

Saturation note [SRC for the facts, ORIG for the policy]: neobrutalism, cream-plus-serif "editorial", and Corporate Memphis are already common defaults per the research. Treat them as high-risk values within their axes; require a subject reason before choosing them.
