---
name: helix-design
description: "Design or redesign distinctive web UI grounded in the subject: landing pages, product pages, dashboards, tool UIs, portfolios, components, visual identity and design tokens. Interview the developer, show two comparable design options at key decisions, and run final browser checks. Use for new web designs, redesigns or anti-slop reviews. Triggers: design a page, compare two design directions, make it look less generic, landing, dashboard, UI, visual identity."
---

# helix-design

Produce web design whose look comes from the subject, not from a favorite template. Work in the order below. Load files only when a step names them.

## Rules that override everything

- The brief's own words always win over axes, atlas, fundamentals and slop-check. If the user pins an aesthetic, execute it well.
- Exception: a brief that conflicts with [floor.md](floor.md) is flagged to the user, not silently obeyed.
- Never use [slop-check.md](slop-check.md) as a pre-generation ban list. It is a post-check only; bans feed the next-favorite swap.

## 1. Brief first (before any style)

Write these down before choosing a font, color or layout:

1. Subject: what this is, in the user's words.
2. Audience: who uses it, in what situation and on which device.
3. Surface type: landing, product page, dashboard, tool UI, content site, portfolio, component, identity.
4. One owned asset: a product primitive, numeral, material, shape-color rule or real photo that only this subject can show. If none exists, design a motif from the subject and record it. Use real sources for facts, product evidence and testimonials. See [atlas/product-geometry.md](atlas/product-geometry.md) for how to mine an asset.
5. Explicit requirements and forbidden things quoted from the brief.
6. What the audience should understand and do first, and what confirms that the action worked.

For site builds, follow the interview in [collaboration.md](collaboration.md). Read the brief, project and assets first, then ask the developer about gaps that affect the design or how to test it. Resolve blocking gaps before styling. A review without a build can work from the supplied page and brief.

## 2. Pick axes

Read [axes.md](axes.md) and follow its procedure. The seven axes are `base`, `material`, `culture`, `type`, `color-logic`, `layout`, `motion`.

- Derive from the subject first: mark each axis locked, narrowed or open.
- Load `.helix/recent-bases.txt` from the user's project (create if missing) and apply the exclusion bands in axes.md. A base the brief locks is kept even if excluded.
- Seed (project name plus date) to draw the narrowed and open axes within the remaining constraints.
- Blend rule: exactly one dominant `base` plus at most one borrowed trait from a second base, stated in one sentence.
- Record the seven values, the seed, and which axes were locked, narrowed or open.

## 3. Load references progressively

Load the atlas card for each direction you intend to preview, plus the borrowed base's card only if you need its one trait.

| `base` value | Card |
|---|---|
| swiss | [atlas/swiss.md](atlas/swiss.md) |
| editorial | [atlas/editorial.md](atlas/editorial.md) |
| brutalist | [atlas/brutalist.md](atlas/brutalist.md) |
| product-geometry | [atlas/product-geometry.md](atlas/product-geometry.md) |
| immersive-webgl | [atlas/immersive-webgl.md](atlas/immersive-webgl.md) |
| craft-restraint | [atlas/craft-restraint.md](atlas/craft-restraint.md) |
| constructivist | no card; use fundamentals only |
| data-first | no card; use [fundamentals/grid.md](fundamentals/grid.md) and [fundamentals/type.md](fundamentals/type.md) |

Then load only the fundamentals the build touches:

- [fundamentals/type.md](fundamentals/type.md): choosing faces, measure, scale.
- [fundamentals/grid.md](fundamentals/grid.md): module, spacing scale, intrinsic layout.
- [fundamentals/color.md](fundamentals/color.md): OKLCH roles, contrast, palette from the subject.
- [fundamentals/motion.md](fundamentals/motion.md): only if `motion` is not `none`.
- [fundamentals/imagery.md](fundamentals/imagery.md): only if the page uses images (low confidence file).

Take principles from references; never copy their assets, faces or signature looks. Each card lists what not to copy.

## 4. Compare directions, plan tokens, then build

For an interactive new design or redesign, follow the A/B checkpoints in [collaboration.md](collaboration.md). When the direction is open, show two responsive first-view previews before building the site. Give each a brief-driven set of axes and keep any locked values. Carry the chosen direction through the primary flow and polish checkpoints wherever there is a meaningful open decision. Record choices and any explicit delegation.

Write a short token plan for the chosen direction before implementation:

- Color: OKLCH roles (ground, text, primary, accent, states) derived from the `color-logic` value, with an sRGB fallback line.
- Type: 1-3 faces, with one sentence on why each fits the brief; a modular scale.
- Space: a spacing scale with distinct group and section steps; the grid module.
- Motion: named easing tokens and durations, or none.
- Imagery: a 6-10 line imagery brief if images are used.
- First viewport: where the owned asset sits and what is largest.

Build to that plan. Write motion inside `prefers-reduced-motion: no-preference`. Use `@supports` for features floor.md marks as needing fallback.

## 5. Render and critique (at most 3 rounds)

Each round:

1. Render in a headless browser and screenshot the first viewport and full page at 1440x900 and 390x844 (the sizes [evals/rubric.md](evals/rubric.md) uses). Add hover, focus or dark shots if the brief needs them.
2. Critique the screenshots against the brief: subject, audience, owned asset, every quoted requirement.
3. Run [floor.md](floor.md) as a pass/fail checklist. Compute contrast; do not eyeball.
4. Run [slop-check.md](slop-check.md): count tells not justified in the plan and score with its bands.
5. If anything fails or the score is sloppy or worse, fix the top three issues by layout impact and start the next round.

Stop after round 3 even if issues remain; report what is left to the user. No screenshot tool available: say so, critique the code instead, and do not claim visual verification.

## 6. Convergence check

Run the convergence check in [slop-check.md](slop-check.md) (step 1 there lists the fields) against the past lines in `.helix/recent-bases.txt`. No stored history means skip and say so. On a hit, redraw unresolved axes with a new seed and rework the first viewport while preserving the decisions already made. If the change would reopen a decision, show the current and revised version for a new choice. Re-check once, then report any remaining hit.

## 7. Verify the selected build and log the base

For a build, follow [verification.md](verification.md) after the chosen options, critique fixes and convergence changes land. Run the checks against that build, rerun affected checks after fixes, and report the evidence and remaining gaps. A visual review alone cannot mark these checks as passed.

After the user accepts the design, append one line for the dominant `base` to `.helix/recent-bases.txt` in the widened 11-column format axes.md defines (date, base, seed, material, culture, type, color-logic, layout, motion, oklch-anchors, first-viewport note). Step 2 reads the same file. Do not log borrowed traits. Brief-locked bases are still logged.

## Evidence note

Atlas, fundamentals, floor and slop-check claims carry evidence labels. Legend across files: `[S]`/`[sourced]`/`[SRC]` sourced in research artifacts; `[S1]` one list only; `[I]`/`[inference]`/`[ORIG]` our inference; `[U]`/`[unverified]` unverified; `[X]` external standard (verify against the spec). Visuals of the references were not screenshot-verified. Treat `[I]` claims as hypotheses, not rules, and prefer the brief and the floor when they disagree with one.

## For maintainers

[evals/briefs.md](evals/briefs.md) and [evals/rubric.md](evals/rubric.md) define the blind A/B protocol against other design skills. They are not loaded at runtime. Re-run the evals after changing axes.md or slop-check.md.
