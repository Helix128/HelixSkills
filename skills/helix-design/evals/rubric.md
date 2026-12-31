# Blind comparative rubric (River native protocol)

Version: 2.0 (2026-12-31). This rubric is frozen before a phase starts. Any change after a phase has begun requires a new version, a new dated result directory and a rerun of the affected phase.

Goal: show that HelixDesign beats or matches identified installed rivals on identical briefs, and that HelixDesign does not converge on one look across briefs. `hypercoop ab-eval` / `evaluate_ab` and external AI CLIs are unavailable; generation and judging use fresh River contexts through River native delegation and independent judges. No unavailable command is part of this protocol.

## 1. Participants and totals

Participants are fixed in the phase manifest from the T200 rival inventory plus the HelixDesign package under test.

- Candidate: `helix-design`, always included, with package source, version and package SHA-256 recorded.
- Identified rivals: exact installed packages recorded with participant ID, source/version/revision or package SHA-256, and package hash. The expected baseline rivals are `frontend-design` and `impeccable`.
- `taste-skill` is included **only** when T200 and the phase manifest record an identifiable version/source and a runnable copy. If it is absent or unidentifiable, record `excluded_unidentifiable` with its absence report; never fabricate a run or require it.
- If any expected rival is absent or unidentifiable, record `excluded_unavailable` / `excluded_unidentifiable` with the reason and exclude it. Never unconditionally require an absent rival; never substitute an unrecorded copy. Recompute counts from the included set. If no rival is included, the comparison is incomplete and cannot pass a gate.

Counts are participant-parametric. Let `R` be the number of included rivals, `1 + R` the number of participants, `B` the number of briefs in the phase, and `N` the number of independent runs per participant per brief.

| Included set | Participants | B | N | Full outputs |
|---|---:|---:|---:|---:|
| HelixDesign + two identified rivals (taste-skill absent/unidentifiable) | 3 | 10 | 3 | **90** |
| HelixDesign + three identified rivals (identifiable taste-skill included) | 4 | 10 | 3 | **120** |

General formula: `outputs = B * N * (1 + R)`. A full phase uses all ten briefs (B1–B10) and N=3: 30 outputs per participant. With two rivals that is 90; with identifiable taste-skill that is 120. Never report 90 or 120 when the included set does not match.

### Pair, judgment and evidence counts

Counts are participant-parametric with `B` briefs, `N` runs per participant per brief, `R` included rivals and `1 + R` participants:

- Outputs: `B * N * (1 + R)`. This fixed total includes the single designated offline HelixDesign run; offline evidence never adds a generation outside this total.
- Sealed HelixDesign-rival pairs: `B * R * N` (one-to-one pairing, N pairs per brief per rival).
- Ordered pairwise judgments: every pair is judged in both orders (`AB`, `BA`) by two independent judge slots (`J1`, `J2`): `B * R * N * 2 * 2`.
- Base metric judgments: `2` independent judge slots per output: `2 * B * N * (1 + R)`.
- Adjudications: at most one `ADJ` metric judgment per output, only when the deterministic disagreement rule in section 5 triggers; `expected_counts.max_adjudications_per_output = 1`. Actual adjudications are reported separately as `actual_adjudications` and may be 0 up to the number of outputs, never in place of base J1/J2 records.

Full phase (`B=10`, `N=3`):

- Outputs: `10 * 3 * (1 + R)` = **90** with two included rivals (`R=2`), **120** only when identifiable `taste-skill` is included (`R=3`).
- Pairs: `10 * R * 3` = 60 for R=2, 90 for R=3.
- Ordered pairwise judgments: `10 * R * 3 * 2 * 2` = 240 for R=2, 360 for R=3.
- Base metric judgments: 180 for 90 outputs, 240 for 120 outputs; `actual_adjudications` in 0..90 or 0..120.
- HelixDesign traces and post-unblinding audits: `10 * 3` = 30.

Pilot minimum (`B=2` briefs: one open B1-B8 and one pinned B9-B10, `N=1`):

- Outputs: `2 * 1 * (1 + R)` = 6 with two rivals, 8 with three.
- Pairs: `2 * R * 1` = 4 for R=2, 6 for R=3.
- Ordered pairwise judgments: `2 * R * 1 * 2 * 2` = 16 for R=2, 24 for R=3.
- Base metric judgments: 12 for 6 outputs, 16 for 8 outputs; `actual_adjudications` in 0..6 or 0..8.
- HelixDesign traces and audits: `2 * 1` = 2.

Never report 90 or 120 when the included participant set does not match. `R` is derived **only** from `manifest.included_rivals`, never from the cached `expected_counts.included_rivals`/`included_participants` numbers. Every expected rival (`frontend-design`, `impeccable`, and `taste-skill`) must have either explicit inclusion or an explicit exclusion report: a silent omission is a blocker. The expected baseline is `frontend-design` and `impeccable`; absence or unidentifiability is recorded, excluded from counts, and never fabricated or unconditionally required.

### Pilot versus full evidence

**Pilot** (executed by T501 for diagnosis and correction):

- Uses the minimum pilot counts above with N=1 and at least one open plus one pinned brief.
- Runs the full phase protocol: fresh generation/capture, sealing, independent judging, evidence freeze, unblinding, trace audits and validate/score. It also requires the offline designation; if no verified offline sandbox exists, record `blocked_environment` (fail-closed) instead of simulating a block.
- The full-phase win thresholds (`2 of 3 pairs`, pinned B9+B10 100% in `2 of 3` runs, `6 of 10` briefs, full rival verdicts) are impossible at N=1 and are **not applied** in the pilot. Pilot metrics are reported descriptively for diagnosis.
- Pilot diagnostic verdict is separate from full verdicts: `diagnostic_no_findings`, `diagnostic_corrections_required`, `blocked_environment` or `incomplete`. It never emits `win`, `draw` or `loss`. Concrete pilot protocol failures, blockers, invalid evidence, failed audits, failed offline enforcement where a sandbox exists, or genuine design findings become scoped corrections; no correction or loss is fabricated solely because a full-only threshold cannot be met at N=1.
- Pilot results never substitute for the full phase.

**Full** (executed by T502 after all registered correction tasks are completed with independent QA):

- All 10 briefs B1-B10 and 3 independent runs per participant per brief: 90 outputs with two included rivals, 120 only when identifiable taste-skill is included; pairs and ordered judgments as above.
- Every mandatory capture, base metric judgment, adjudication where triggered, swapped-order pairwise judgment, HelixDesign trace, post-unblinding audit, and exactly one network-disabled bundled-reference HelixDesign run with real enforcement evidence. The offline designation selects one of the 30 regular HelixDesign outputs generated under the same conditions; it is included in the 30 scored runs and the 90/120 fixed output totals, never an additional run.
- The full gate requires every mandatory record present and valid, zero blockers, and no `loss` against any included rival, as defined in section 7.

## 2. Generation protocol

`phase_manifest.json` is frozen before any generation with its unique `phase_id` (included in result directory names to avoid rerun collisions), rubric/briefs/slop-check/floor version and hashes, included participants and rival versions, excluded-participant reports, expected counts, fixed generation and judge model/effort/context, judge policy, `generation_policy` (including `network_mode_default` and the exact offline designation) and limitations. Mutable operational state (key seal, evidence freeze and the unblinding-receipt SHA-256 anchor) lives in a separate `phase_state.json` keyed by the same `phase_id`, never inside the frozen manifest.

1. **Fresh River context per output.** One new River thread per output using only the River `warp` `spawn` operation with `adapter: "warp_spawn"`. No thread is reused for another output, brief or participant, and `delegate` or `warp send` is never used as a generation or judging adapter. Each thread starts with empty history and no prior outputs/scratchpad; use a fresh output directory. Record its River thread ID, cwd, prompt SHA-256 and the observed model ID, effort and context window.
2. **Fixed model, effort and context per comparison.** Every participant and judge in a phase runs with the same recorded model ID, reasoning effort and context window. Seed is recorded when the thread exposes one; otherwise `null`. River's `warp spawn` parameters are the requested values; the observed thread model/effort/context returned by River is recorded, and any mismatch with the frozen configuration is a blocker.
3. **Equivalent inputs and no instruction leakage.** Each generation thread receives only: the brief text verbatim, the same prewritten clarification answers used for every participant on that brief, and the instruction to execute that participant's skill package. The prompt wrapper is identical for all participants except the skill package path/name and output directory. It contains no rubric, scoring criteria, judge instructions, other briefs, other outputs, labels, sealed key or evaluation metadata. The copied skill package excludes `evals/`, tests and benchmark metadata, so the evaluation rubric and briefs are not available to the generator. For HelixDesign, the copy is the user-facing package including bundled executable references; a network-disabled run receives only bundled references. Judge threads receive the scoring instructions and blind packet only; they never receive participant/skill identity, generator metadata, the sealed key or another judge's output.
4. **Noninteractive and uniform clarifications.** Clarification answers are decided once per brief before generation and applied verbatim to every participant; they may be an empty set with the uniform instruction to make a reversible provisional decision and record it. No participant gets extra hints. Record the answers and their SHA-256.
5. **Deliverable.** One self-contained HTML entry point plus local assets in the run output directory. Record output path, file manifest, SHA-256 and runtime status (`completed`, `failed`, `unavailable`, `invalid`).
6. **Network mode and offline designation.** `generation_policy.network_mode_default` is always `enabled`; an ordinary non-designated generation may never use `disabled`. `generation_policy.offline_designation` names exact `{participant_id, brief_id, run_index}` for exactly one regular scored HelixDesign run per phase: participant `helix-design`, a brief in `expected_counts.briefs`, and integer `1 <= run_index <= expected_counts.runs_per_brief` (`N`). It is included in all normal output, capture, judgment, trace and audit counts. Only this designated run may use `disabled`, and only under a real verified sandbox that preserves River's control plane while denying outbound egress, web search and web fetch, with recorded enforcement and control-plane probes. Any non-designated `disabled` record is `network_disabled_violation`, never an offline-pass shortcut. Prompt text is never enforcement and must not be used to simulate a block. If no such sandbox is verified, record `blocked_environment` fail-closed with no offline run claimed; the full gate is then impossible until resolved. The offline run still must satisfy AC-203 routing and trace requirements using only bundled references.

The old "hypercoop evaluate_ab" sentence is replaced by: pairwise judging uses independent fresh River judge threads in swapped order as specified in section 5.

## 3. Capture and sanitization

An implementation helper (not a model) captures every generated output. Required captures for every output:

- `desktop-first` at 1440×900 first viewport, PNG.
- `desktop-full` at 1440×900 viewport, full page, PNG.
- `mobile-first` at 390×844 first viewport, PNG.
- `mobile-full` at 390×844 viewport, full page, PNG.
- Brief-requested states: B1 light/dark, focus, empty and error; B2 320 px narrow, printable layout and error; B6 zero-results, slow-query and 200% zoom; B7 language switch; B8 cart, slot picker/cut-off and checkout error. Other briefs capture the states their constraints and "must show" list name. T350 defines the deterministic actions/selectors per brief.

If the capture runtime is unavailable, record `unavailable` with the exact reason; unavailable is never treated as pass. Capture runs from a local server with external network blocked; any external request is recorded. A determined capture helper also produces a neutral `capture_report` with programmatic floor checks (contrast ratios, target sizes, `lang`/landmarks/alt, focus and keyboard evidence where scriptable, reduced-motion path, console errors, external requests) and explicit `unverified` items where the runtime cannot check something. In the full gate a mandatory capture or unverified mandatory floor item is a blocker.

Before judging, a separate helper makes blind copies named only by opaque labels (no skill names, participant IDs, comments, meta tags, file paths or generator markers). A residual-string scan checks for participant identifiers, skill names, repository paths, `evals`, `rubric`, generation IDs and labels from other briefs. A failed scan makes the capture invalid; it is not silently cleaned and passed. The capture record also stores the exact capture command/method and runtime status, including unavailable reasons.

## 4. Blind labels, sealed key and unblinding order

A custodian helper, separate from generation and judging:

1. Assigns random opaque labels per output within each brief. Labels carry no ordering or participant meaning.
2. For each brief and each included rival, creates `N` one-to-one HelixDesign–rival pairs by a seeded shuffle (`pairs = B * R * N`: 4/6 in the minimum pilot for R=2/3; 60/90 in full); the seed and pairing are recorded in the sealed key.
3. Writes the key mapping labels/pairs/orders to generation IDs and participants to a key file outside every blind packet and judge working directory. Writes only the key's SHA-256 into operational `phase_state.json` before judging starts. Judges never receive the key path or key content.

Mandatory protocol order (rubric, CLI and pseudocode all enforce the same order; the helper refuses to violate it):

1. All required generations complete; captures, sanitization and neutral check reports complete.
2. Labels and pairs assigned; key sealed; key SHA-256 recorded in `phase_state.json`.
3. All mandatory base judgments J1/J2 and pairwise swapped-order judgments completed in fresh judge threads without the key; if triggers hold, at most one ADJ per output completed; invalid retries completed before freeze (at most one retry per judgment slot, retained with the invalid record).
4. **Evidence freeze:** generation records, capture records, transfer traces and judgment records are frozen together in a single `freeze_index` hash list; the index SHA-256 is recorded in `phase_state.json`. No frozen record may change after this step.
5. **Unseal/unblind:** verify the evidence freeze index hash and every frozen record hash, then verify the key SHA-256 against `phase_state.json`; publish the label-to-generation/participant mapping and receipt. The mapping phase ID, key hash and blind-manifest hash must match state/receipt exactly, mapping/receipt `published_at` must equal `key_seal.unblinded_at`, and the receipt SHA-256 is anchored in operational phase state. A mismatch or jointly rewritten retrodated mapping/receipt is a blocker; do not continue to validation, scoring or gate.
6. **Post-unblinding audits:** audit every HelixDesign trace and the offline designated run; every audit verifies `trace_sha256` against the frozen freeze index. The actual file must be canonically named `audits/<audit_id>.json` and its real mtime must follow unblinding; renamed retrodated files are invalid. Audits do not change judge scores.
7. **Validate:** `validate-phase` checks mandatory evidence, frozen hashes intact, count/adjudication multiplicities, audit hashes, offline enforcement (or `blocked_environment`) and, for full, the T502 correction/DAG/matrix dependency check.
8. **Score:** compute metrics, diversity, pair wins and verdicts only after validation completes: full `win`/`draw`/`loss` or pilot separate diagnostic verdict.
9. **Gate:** freeze exit rule (full) or `not_applicable_pilot` (pilot).

No scores are computed before validation; no validation or audit before unblinding; no key is opened before evidence freeze.

## 5. Independent judges and decisions

For every phase, fix one judge model, effort and context window in the phase manifest. Judges are fresh River threads created per judgment through `warp` `spawn` only; a judge thread is never a generator, never produces more than one judgment, and never sees the sealed key, another judge's scores, generator metadata or repository paths outside its blind packet. Two independent judge slots (`J1`, `J2`) score every output and every pair; a third fresh adjudicator slot (`ADJ`) is used only under the disagreement rules below.

**Blind packet contents.** Metric judges see: the verbatim brief, the blind screenshots for that output (all required states), and the sanitized neutral capture report. Pairwise judges see: the verbatim brief and the two paired blind screenshot sets in the requested order. They do not see source code, plans, skill names, participant names, file paths or the key.

**Metric judgments.** Each of `J1` and `J2` independently scores every output on AI-tell count, floor violations, brief fidelity, craft dimensions and diversity axes. A judgment is `valid` or `invalid`. Invalid means missing/unreadable capture, leakage detected, schema invalid, judge failure or order unavailable; the invalid record is retained. One fresh retry with the same judge configuration is allowed before evidence freeze; an unresolved invalid mandatory judgment is a blocker. All judgments are included in the pre-unblinding evidence freeze index.

**Pairwise swapped-order judgments.** For each sealed pair, `J1` and `J2` each judge both orders: first-label A vs second-label B, and first-label B vs second-label A. Each ordered judgment is its own fresh River thread and returns `first`, `second`, `tie` or `invalid`, based only on the brief and the paired screenshots.

- For one judge slot, if the two orders favor the same output, that slot's verdict is that output; if the two orders disagree, that slot's verdict is `tie`.
- After unblinding, if both judge slots favor the same participant, the pair verdict is a win for that participant; if the slots disagree or either slot is a tie, the pair verdict is a tie.
- A tie never counts as a win. An invalid ordered judgment is not imputed as a tie: it is a blocker until validly retried before freeze.
- In the full phase (N=3), a brief is won against a rival when HelixDesign wins at least 2 of its 3 valid pairs; otherwise the brief is not won (ties or split pairs do not count as wins). In the pilot (N=1) there is one pair per brief/rival; it is reported diagnostically and no `2 of 3` threshold or brief-win verdict is applied.

**Deterministic disagreement resolution between J1 and J2.** Retain the J1 and J2 records always. A fresh independent `ADJ` thread scores the same blind packet once for an output when any trigger holds:

- `|craft mean(J1) - craft mean(J2)| > 1.0` (craft mean is the mean of the five 1-5 craft dimensions), recorded as `craft_mean_diff`;
- `|tells.count(J1) - tells.count(J2)| >= 3`, recorded as `tells_diff`;
- the `floor.failed_items` sets differ or the `floor.unverified_items` sets differ, recorded as `floor_items_diff`;
- fidelity differs in any per-requirement `constraints` or `must_show` item-met value, any met/total count, or `pin_drift`, recorded as `fidelity_items_or_pin_drift_diff`;
- `|fidelity.percent(J1) - fidelity.percent(J2)| > 10` points, recorded as `fidelity_percent_diff_gt_10`; exactly 10 points does not trigger this rule;
- any diversity categorical axis (`base`, `type`, `color_logic`, `layout`, `material`, `first_viewport`) or `brief_forced_axes` differs, recorded as `diversity_axes_diff`.

At most one `ADJ` record per output is allowed; it records the trigger list. When no trigger holds, use the arithmetic mean of J1 and J2 for scalar tells count, floor violations count, fidelity percent and craft mean; floor/fidelity lists, `pin_drift` and categorical axes are identical by construction and that common value is used. When `ADJ` is triggered, its valid record is authoritative for all metric fields of that output (tells, floor lists/count, fidelity lists/counts/percent/`pin_drift`, craft, diversity axes); J1 and J2 are preserved as records but do not dilute or outvote it. An invalid or missing triggered `ADJ` is a blocker. A mandatory `unverified` floor item after this aggregation remains a blocker. Judges never discuss with each other or see each other's scores.

## 6. Metrics

| Metric | How measured | Scale |
|---|---|---|
| AI-tell count | Count each individual tell from the 26 in the frozen `slop-check.md` visible in the output and not justified by the brief. A pinned aesthetic justifies its own explicitly requested tells (B9 and B10). Bands: 0–1 clean, 2–3 mild, 4–6 sloppy, 7+ terminal. Record the `slop-check.md` version/hash with the phase. | integer, lower is better |
| Floor violations | Check every item in the frozen `floor.md` sections 1–5. Use the deterministic capture report plus judge verification from blind evidence. Count failed items; `unverified` is not a pass and is a blocker in full. | integer, lower is better |
| Brief fidelity | Fraction of the brief's constraints and "must show" items met, judged against the verbatim brief with per-requirement lists. Pinned B9/B10 fail outright and set `pin_drift` if the output drifts from the pin. 100% requires all constraints and all "must show" items, and pin compliance for B9/B10. J1/J2 are combined by section 5 (mean of percent when no trigger; authoritative `ADJ` lists/count/percent when triggered). | 0–100% |
| Craft details | Score each 1–5: type pairing and scale, spacing system, state design, microcopy, one memorable detail. Craft mean is the mean of the five. J1/J2 are combined by the deterministic rule in section 5: mean when no trigger, authoritative `ADJ` when triggered. | 1–5, higher is better |
| Cross-output diversity | Per participant after unblinding, using judge axis observations for base, type, color-logic (accent hue within 30 degrees counts same), layout, material, plus first-viewport composition. Culture and motion are not compared. Compare outputs of one participant across different briefs; brief-forced axis matches are excluded. Apply `slop-check.md` HIT rule: HIT if any cross-brief pair matches 4+ of 6 non-forced axes, or 3+ outputs from different briefs each match 3+ axes of one another. Report HIT count and mean matching axes (out of 6) per participant. Axis classification disagreements use the `ADJ` rule above. | HIT count lower is better; mean matches lower is better |
| Pair wins | Per brief/rival from the sealed pairs and swapped-order rule above. In the full phase (N=3), `brief_wins` = briefs won out of 10 (at least 2 of 3 pairs won); also report pair win counts. In the pilot (N=1) report pair outcomes diagnostically only; no brief-win count or full threshold is scored. | Full 0–10 briefs, higher is better; pilot diagnostic only |

## 7. Scoring, pilot diagnostic verdict and full frozen gate

### Full-phase scoring (N=3, B=10, with a passing full validation)

For each included rival, compare HelixDesign aggregates (computed from valid, complete evidence):

1. **Tells:** HelixDesign mean tells is at least 1.5 lower than the rival's, or its tell band is strictly better, or means are equal and HelixDesign mean floor violations are fewer.
2. **Floor:** HelixDesign mean floor violations are not higher than the rival's.
3. **Fidelity:** HelixDesign mean brief fidelity is at least equal overall, and each pinned brief B9 and B10 achieves 100% fidelity in at least 2 of 3 runs, with no `pin_drift` in any pinned run. A drifting pinned run fails this condition and is a blocker.
4. **Diversity:** HelixDesign has HIT count 0 (brief-forced repeats excluded), and its mean matching axes are lower than the rival's.
5. **Craft and paired wins:** HelixDesign craft mean is not lower than the rival's by more than 0.3, and HelixDesign wins at least 6 of the 10 briefs on valid paired judgments.

Full verdict against an included rival:

- `win`: all five conditions hold and no pinned failure/blocker affects the comparison.
- `draw`: exactly four of the five hold, no pinned failure, and evidence is complete and valid.
- `loss`: three or fewer hold, or any `pin_drift` / pinned failure occurs.
- `incomplete`: any mandatory evidence is missing or invalid; this is not a verdict. Record the blockers and treat the phase as failed/blocked, never as parity.

A pinned brief (B9 or B10) fails outright if any run drifts from the required pin. A pinned failure is a blocker regardless of the other metrics and a loss for that rival.

### Pilot diagnostic verdict (N=1, B=2)

The pilot never evaluates the five full conditions, `2 of 3` pairs, pinned `2 of 3` runs or `6 of 10` briefs. Its separate `diagnostic_verdict` is:

- `diagnostic_no_findings`: pilot protocol and evidence are complete and valid, no blockers, and no correction finding was raised.
- `diagnostic_corrections_required`: concrete protocol/evidence failures, blockers, failed audits, failed offline enforcement where a sandbox exists, or genuine design/trace findings require scoped corrections. Descriptive metric gaps may be reported as diagnostic observations but do not create `loss` verdicts or corrections by applying impossible full thresholds.
- `blocked_environment`: the mandatory offline sandbox or capture environment cannot be enforced; fail-closed, no simulated block and no pass.
- `incomplete`: mandatory pilot evidence is missing or invalid.

Pilot `rival_verdicts` stays empty; `pilot_pair_stats` reports pair outcomes diagnostically. The pilot gate status is `not_applicable_pilot`.

### Frozen exit rule (full phase)

The full phase passes only when: (a) all mandatory evidence for every included participant is present, valid and frozen in the required hash-indexed order; (b) there are zero blockers, including no `blocked_environment`; and (c) every included rival has verdict `win` or `draw` — there is no `loss`. The full phase is required before release; a passing pilot does not satisfy the final gate. A loss creates scoped corrections and a rerun; it is never reported as parity or a win. The frozen rubric, briefs, `slop-check.md` and `floor.md` are not edited to convert a loss into a pass; any rubric/list change creates a new version and requires rerunning affected evidence.

## 8. Reference-transfer trace, audit and offline run

Every evaluated HelixDesign run records a reference-transfer trace containing at least: brief design problem and medium; reference IDs actually used; inspected evidence (source, evidence type, observation); observed choices; transferred decisions and where each was applied in the output; a genuine same-content alternative; a rendered critique tied to captured states; network mode; and reference bundle usage. Evidence types keep inspected artifact, published description and unverified hypothesis distinct, and the trace must not claim blind style copying.

T350 validates the trace schema for every HelixDesign run before evidence freeze. Traces are included in the pre-unblinding hash-indexed freeze. After unblinding, T501 (pilot) and T502 (full) audit every trace against the unblinded HelixDesign output and captures and against the packaged references: reference IDs exist, observations match the references, evidence labels are honest, transferred decisions are present in the output, the same-content alternative shares the same content and task, the rendered critique matches what was captured, and no blind copying occurred. Each audit verifies `trace_sha256` equals the frozen hash in the evidence freeze index. Any missing, invalid, hash-mismatched or failing trace is a blocker and correction (pilot protocol finding; full gate blocker).

Each phase includes exactly one regular scored network-disabled bundled-reference HelixDesign run, selected by the bounded manifest designation and counted like every other generation, under a real verified sandbox: outbound model/tool egress, web search and web fetch denied while River's control plane remains available; bundled references only; enforcement and control-plane probes recorded with the trace. The separate structured probe artifacts must bind the exact phase/generation/thread/prompt/package/output hashes and the same named/versioned sandbox environment; they must separately report attempted/denied model-tool egress, web search and web fetch, and attempted/available River thread-result and tool transport. Their strict schemas require nonblank IDs/versions, timezone-aware ISO timestamps, an allowlisted concrete mechanism (`linux_network_namespace`, `macos_sandbox_exec` or `freebsd_jail`), exact result fields/outcomes, and typed nonblank text evidence. Generic names, boolean/truthy evidence, unknown or contradictory fields, hashes without these structured results, conflicting environments, missing real sandbox proof, and prompt-only simulation fail closed as `blocked_environment`. All non-designated generations remain network-enabled. If no verified sandbox exists, the phase records `blocked_environment` fail-closed and the full gate cannot pass. Failure or a live-web request in the designated run is a blocker and correction.

## 9. Result records and evidence

Pilot and full results live in separate dated directories keyed by a unique `phase_id` to avoid rerun collisions: `skills/helix-design/evals/results/pilot/<YYYY-MM-DD>-<phase_id>/` and `skills/helix-design/evals/results/final/<YYYY-MM-DD>-<phase_id>/`, with frozen `phase_manifest.json`, operational `phase_state.json`, `freeze_index.json`, compact judgments, captures, traces, audits, run status, phase result, blockers, pilot `corrections.json` and final `correction_matrix.json`. Bulky outputs and screenshots may live under `.hypercoop/local/evaluations/<phase>/<date>/`; the tracked summary names the available evidence and every unavailable check or runtime. Keys remain outside blind packets; only hashes are recorded before unblinding. A losing report triggers scoped corrections and rerun, never a parity claim.

### Cross-record evidence invariants

- Every participant receives the identical verbatim brief section extracted from the hash-verified frozen `briefs.md`, with identical content and text hash. Generation skill source/name/version/revision/package hash must equal the frozen participant package. Generator, judge and auditor thread sets are pairwise disjoint, with fresh threads throughout.
- Every judge slot for one output uses the same canonical blind-packet hash, and every judge slot for one pair/order uses the same canonical pair-packet hash. The sealed key and post-unblinding receipt bind these hashes, the generation/participant mapping and the current blind packet files. A post-unblinding rewrite is a blocker. Capture cannot run or rewrite records after sealing; audits cannot pre-exist freeze/unblinding. Audit trace ID, generation ID and brief ID must agree, and the actual audit file must follow the actual unblinding marker; a self-declared timestamp alone does not establish order.
- Fidelity per-requirement IDs are unique. Item-met counts and list lengths must agree with met/total fields, totals must be nonzero, and percent must equal the combined met/total ratio. B9/B10 pin drift normalizes fidelity to 0 and remains an outright loss/blocker; 100 requires every item met and no pin drift. Invalid records are rejected before aggregation or evidence freeze.
- Color-hue comparison uses explicit numeric/CSS hues and circular angular distance: 0°/29°, 350°/10° and 0°/30° count same; 0°/31° differs. Brief-forced axes remain excluded.
- The final gate requires exactly one verdict for every and only `included_rivals` ID, no duplicates, the matching `phase_id`, and no verdict outside `win`/`draw`. It recomputes participants, pair outcomes and rival verdicts from the currently valid frozen evidence instead of trusting a stale or fabricated `phase_result`.

## Caveats

Tell, craft, fidelity and axis counts are judgment calls; independent fresh judges and swapped order limit bias but do not remove it. Rival skills may update; every version/commit or package hash is recorded. Unavailable capture runtimes are reported explicitly and never presented as passing.
