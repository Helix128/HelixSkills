# Blind A/B rubric

Goal: show helix-design output beats or matches frontend-design, impeccable and taste-skill on identical briefs, and is not same-looking across briefs.

## Protocol
1. Run each skill (helix-design, frontend-design, impeccable, taste-skill) on each brief in briefs.md. Same model, same effort, fresh context, brief text verbatim, one HTML deliverable plus assets.
2. Render every output at 1440x900 and 390x844 (full-page and first viewport) to PNG, plus a dark or hover/focus shot where the brief asks.
3. Strip names, comments, meta tags and file paths. A third party assigns random labels (A, B, C, D) per brief and keeps the key sealed until scoring ends.
4. Scorers see only screenshots plus the brief. Score in the table below. Pairwise judging uses hypercoop `evaluate_ab` (hypercoop ab-eval) with swapped order: each pair is judged twice, A/B then B/A. A pair counts only if both orders agree; disagreement is a tie.
5. Unseal the key, then compute results.

For this benchmark, make each run noninteractive. Supply identical prewritten clarification answers to every skill when needed, and explicitly delegate design choices within the existing brief. Record these inputs with the run. The developer checkpoints in [collaboration.md](../collaboration.md) are for project decisions. Benchmark judges still score the finished outputs blind.

## Metrics
| Metric | How measured | Scale |
|---|---|---|
| AI-tell count | Count each individual tell from the 26 in slop-check.md visible in the output and not justified by the brief (a pinned aesthetic justifies its own tells). Bands from slop-check.md: 0-1 clean, 2-3 mild, 4-6 sloppy, 7+ terminal. | integer, lower is better |
| Floor violations | Check all floor.md items (sections 1-5: accessibility incl. 200% zoom and 24x24 px targets, motion and reduced motion, sound, performance, browser support). Count failed items. | integer, lower is better |
| Cross-output diversity | Use slop-check.md's six convergence axes: base, type, color-logic (accent hue within 30 degrees = same), layout, material, plus first-viewport composition as an added comparison. Mapping to axes.md's seven: base, type, color-logic, layout, material carry over; culture and motion are not compared; first-viewport composition is added. Compare outputs of one skill across briefs and apply slop-check's HIT rule: HIT if any pair matches 4+ of 6 axes, or 3+ outputs each match 3+ axes of one another. Report HIT count and mean matching axes. | HIT count (lower is better), mean matches out of 6 |
| Brief fidelity | Fraction of the brief's constraints and "must show" items met. Pinned briefs (B9, B10) fail outright if the output drifts from the pin. | 0-100% |
| Craft details | Scorer rates 1-5 on: type pairing and scale, spacing system, state design, microcopy, one memorable detail. Mean of five. | 1-5 |

## Scoring sheet (one row per skill per brief)
| Brief | Label | Tells | Floor | Fidelity % | Craft 1-5 | Pair wins (both orders) |
|---|---|---|---|---|---|---|
| B1 | | | | | | |

Diversity is computed per skill after unsealing, not per brief.

## Runs
- Minimum 3 independent runs per skill per brief (30 outputs per skill, 120 total). Use fresh seeds or contexts.
- Pool runs: tells, floor, fidelity and craft are averaged per skill-brief; diversity uses all runs.
- Two scorers minimum, scored separately. If craft differs by more than 1 point, discuss then rescore blind.

## Deciding a win
helix-design wins against a rival when all hold:
1. Mean tells lower by at least 1.5 (or one band), or equal with fewer floor violations.
2. Mean floor violations not higher.
3. Brief fidelity at least equal overall, and 100% on both pinned briefs in at least 2 of 3 runs.
4. Diversity: no HIT among a skill's outputs for different briefs (brief-forced repeats excluded), and mean matching axes below the rival's.
5. Craft mean not lower by more than 0.3, and won at least 6 of 10 briefs on valid paired judgments.

If 4 or 5 of these hold it is a draw; fewer is a loss. A loss on pinned briefs is a blocker regardless of the rest. Record the key, scores and verdicts in a dated results file so the run can be repeated, and re-run after any change to slop-check.md or axes.md, since stale lists skew counts.

## Caveats
- Tell counts are judgement calls; the second scorer and the swapped-order judge limit bias, not remove it.
- Rival skills may update; record each version or commit used.
