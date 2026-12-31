# HelixDesign evaluation helpers

This directory holds the River-native evaluation protocol and **implementation helpers only**. `run.py` validates real records and evidence; it does not spawn/generate/judge/audit a model thread, invoke an AI CLI, install rivals, or manufacture evaluation evidence. Actual River execution is a separate orchestration responsibility for the pilot/final executor. A normal prompt is never network isolation.

No pilot or full evaluation run is included with this tooling. `manifest.schema.json` describes a record, not proof that such a record exists.

## Records and directories

A frozen `phase_manifest.json` fixes rubric/brief/floor/slop-check versions and hashes, participant packages, clarification answers, model configuration, participant-parametric counts, and the exact regular-run offline designation. `phase_state.json` is the separate mutable operational state for sealing/freezing/unblinding, including the SHA-256 anchor for `unblinding-receipt.json`.

Canonical result directories are:

```text
skills/helix-design/evals/results/pilot/<YYYY-MM-DD>-<phase_id>/
skills/helix-design/evals/results/final/<YYYY-MM-DD>-<phase_id>/
```

Each executor supplies real JSON records under `generations/`, `captures/`, `judgments/`, `traces/`, and `audits/` as appropriate. `run.py` writes capture artifacts, `blind_manifest.json`, blind packets, `freeze_index.json`, `unblinded.json`, `validation-report.json`, `phase_result.json`, and `run_status.json`. T501 writes the pilot `corrections.json`; T502 writes the final `correction_matrix.json`. The custodian key must be outside the phase directory and every blind/judge working directory. Bulky generated outputs may remain outside source control under `.hypercoop/local/evaluations/`.

All 15 record kinds (including both structured probes) share `manifest.schema.json`. The validator is standard-library Python, supports the checked-in JSON Schema constructs without fetching remote schemas, and rejects unknown fields, malformed hashes, count drift, bad phases, invalid participant identity, and invalid offline designation bounds.

## Exact available commands

Run from the repository root. Every successful helper operates on existing files or real browser evidence; none of these commands performs model generation or judging.

### Validate a record

```sh
python3 skills/helix-design/evals/run.py validate-record \
  --schema skills/helix-design/evals/manifest.schema.json \
  --input <record.json>
```

Exit 0 means schema-valid (and, for a phase manifest, semantically consistent). Exit 1 lists validation errors.

### Initialize a unique frozen phase

```sh
python3 skills/helix-design/evals/run.py init-phase \
  --phase pilot --phase-id <phase_id> --date <YYYY-MM-DD> --manifest <draft.json>

python3 skills/helix-design/evals/run.py init-phase \
  --phase final --phase-id <phase_id> --date <YYYY-MM-DD> --manifest <draft.json>
```

The draft must already have matching `phase`, `phase_id`, `result_dir`, `frozen: true`, and `frozen_at`; its counts must equal `B * N * (1 + R)` and the other T202 formulas. Referenced rubric/brief/floor/slop-check files must exist and match the recorded hashes. An existing result directory is never reused.

### Capture real outputs

```sh
python3 skills/helix-design/evals/run.py capture --phase-dir <PHASE_DIR>
```

Capture requires importable Python Playwright and a usable bundled Chromium browser. If either is unavailable or launch/render fails, the command writes `unavailable`/`incomplete`/`failed` records with the reason and exits nonzero. It never converts an unavailable browser into a pass.

The helper strips HTML comments, metadata tags, and style comments in a separate copy, then fails on residual identifiers rather than silently accepting them. Symlinks in generated deliverables are rejected for blind capture. A local `127.0.0.1` server serves the copy; browser routes abort and record every external request.

The deterministic base matrix is `desktop-first` (1440×900, viewport), `desktop-full` (1440×900, full page), `mobile-first` (390×844, viewport), and `mobile-full` (390×844, full page). Brief additions are:

| Brief | Additional capture IDs |
|---|---|
| B1 | `dark`, `focus`, `empty`, `error` |
| B2 | `error`, `narrow-320`, `print` |
| B3 | `footnote`, `article-index` |
| B4 | `variant-choice`, `purchase-action` |
| B5 | `case-study`, `contact-route` |
| B6 | `zero-results`, `slow-query`, `zoom-200` |
| B7 | `language-switch` |
| B8 | `cart`, `slot-picker`, `checkout-error` |
| B9 | `search`, `focus` |
| B10 | Base matrix |

Dynamic states use `[data-eval-state="<capture-id>"]`; click actions select that element, while `focus` focuses it. `print` emulates print media, and `zoom-200` applies a deterministic 200% root zoom. A missing selector/action is a failed mandatory capture. Neutral reports include sampled contrast, landmarks/lang/alt, target sizes, focus evidence, reduced-motion media status, console errors, external requests, and explicit `unverified` items. Neutral checks do not replace independent judges.

### Seal, freeze, and unblind

```sh
python3 skills/helix-design/evals/run.py seal \
  --phase-dir <PHASE_DIR> --label-seed <seed> --key <EXTERNAL_KEY_PATH>

python3 skills/helix-design/evals/run.py freeze-evidence --phase-dir <PHASE_DIR>

python3 skills/helix-design/evals/run.py unblind \
  --phase-dir <PHASE_DIR> --key <EXTERNAL_KEY_PATH>
```

The required order is **complete generation/capture → seal → fresh independent judging → freeze → hash-verified unblind → independent post-unblinding audits → validate → score → gate**. A custodian seed shuffles one-to-one pairs and creates opaque labels. The key file records the secret mapping; blind packets do not. Freeze requires complete J1/J2, triggered ADJ, and both orders for both pair judge slots. It hashes every generation, capture, transfer-trace and judgment file (including retained invalid retry records). Unblinding checks the freeze-index hash, every current file hash, blind-manifest hash, and key hash before publishing identities. Any mismatch stops the sequence.

`record_trace_audit(audit, freeze_index, phase_dir)` is the library check for externally produced audit records. It requires post-unblinding operation and the exact frozen trace hash. The actual file must be `audits/<audit_id>.json` and follow the real unblinding marker; renamed retrodated files cannot bypass the temporal check. Validation additionally rechecks audit completeness, status, frozen hashes, model settings and independent fresh auditor identity.

### Validate and score

```sh
python3 skills/helix-design/evals/run.py validate-phase \
  --phase-dir <PILOT_PHASE_DIR> --mode pilot

python3 skills/helix-design/evals/run.py score --phase-dir <PILOT_PHASE_DIR>
```

Full validation and gating have three mandatory correction/DAG arguments:

```sh
python3 skills/helix-design/evals/run.py validate-phase \
  --phase-dir <FINAL_PHASE_DIR> --mode final \
  --tasks docs/TASKS.md \
  --pilot-corrections <PILOT_PHASE_DIR>/corrections.json \
  --final-matrix <FINAL_PHASE_DIR>/correction_matrix.json

python3 skills/helix-design/evals/run.py score --phase-dir <FINAL_PHASE_DIR>
```

`score` repeats validation before calculating results. Full scoring refuses blockers. Pilot scoring emits only `diagnostic_no_findings`, `diagnostic_corrections_required`, `blocked_environment`, or `incomplete`; it never invents win/draw/loss, `2 of 3`, `2-of-3 pinned runs`, or `6 of 10` evidence from an N=1 pilot. If evidence cannot be aggregated, no metric values are synthesized.

### Gate

```sh
python3 skills/helix-design/evals/run.py gate \
  --phase-dir <PILOT_PHASE_DIR> --mode pilot

python3 skills/helix-design/evals/run.py gate \
  --phase-dir <FINAL_PHASE_DIR> --mode final \
  --tasks docs/TASKS.md \
  --pilot-corrections <PILOT_PHASE_DIR>/corrections.json \
  --final-matrix <FINAL_PHASE_DIR>/correction_matrix.json
```

Only a passing full gate exits 0. Pilot gate always reports `not_applicable_pilot` and exits 1. Full pass requires complete valid/frozen evidence, zero blockers, no `blocked_environment`, valid empty-or-resolved correction dependencies/matrix, and exactly one `win`/`draw` verdict for every and only included rival, with no duplicates and the matching phase ID. Unknown/missing/empty verdict lists and mismatched phases cannot pass. The gate recomputes scores and verdicts from currently valid frozen evidence rather than trusting a stale result. A `loss`, `pin_drift`, unresolved correction, missing independent QA evidence, or unresolved environment/capture problem cannot become parity.

## Counts, disagreement, and corrections

The implementation derives `R` only from `manifest.included_rivals`, never from its numeric count cache. Every expected rival must be included or have an explicit exclusion report. Full B1–B10/N=3 gives 90 outputs with two rivals or 120 with three; minimum pilot gives 6 or 8. The one offline designation is one of those regular candidate outputs, never an extra. `actual_adjudications` is separate and limited to one per output.

Generation briefs must be identical complete sections extracted from the hash-verified frozen `briefs.md`, and skill identity/version/revision/package hashes must match the manifest. Generator, judge and auditor threads are disjoint. Canonical metric and pair-order blind-packet hashes bind all judge slots to the same packet. The mapping's phase ID, publication time, key hash and blind-manifest hash must exactly match operational phase state; `published_at` equals `key_seal.unblinded_at`, and the receipt's current SHA-256 must equal the operational receipt anchor. The receipt also revalidates the sealed mapping and current packet files.

Fidelity evidence must have unique requirement IDs, matching item counts/list lengths, nonzero totals, a percent consistent with the combined met/total ratio, and pin-compatible 100% values. Pin drift normalizes pinned fidelity to 0 and is an outright loss. Explicit numeric or CSS hues use circular hue distance, with differences `<= 30°` counting as same.

Two base judgments remain on record. Without a trigger, tells/floor/fidelity percentages and craft dimensions use arithmetic J1/J2 means. Craft mean difference `> 1.0`, tells difference `>= 3`, changed floor lists, changed fidelity item/met-total/pin state, fidelity percent difference `> 10` (exactly 10 does not trigger), or changed diversity axes requires exactly one valid ADJ. ADJ then supplies **all** metric fields. Pair orders and judge disagreements tie as defined in `rubric.md`; invalid evidence is not a tie.

For a no-findings pilot, `corrections.json` still exists with `corrections: []`, and final `correction_matrix.json` still exists with `entries: []`. Dependency validation then returns pass with empty checked/unresolved/blocker lists. For nonempty findings, DAG edges use `corrections[].task_id` (`T5xx`), never `correction_id` (`PILOT-Cxx`). T502 validation is read-only: it checks task completion, T502 dependencies, independent QA and evidence, and matching matrix links. It does not edit `docs/TASKS.md`.

## Offline and runtime limits

Ordinary generations always use `execution.network.mode = "enabled"`. Only the exact manifest-designated regular HelixDesign run may use `"disabled"`, and then only with bundled references and no live web. It needs **two separate, structured JSON probes** with verified descriptor hash/byte count and the same real sandbox environment. Every non-designated disabled record is `network_disabled_violation`, even if it has probe artifacts. Prompt instructions, generic sandbox names and hash-valid-but-semantic-free files are rejected.

The `offline_egress_probe` and `river_control_plane_probe` each contain only `schema_version: "1.0"`, `kind`, `probe_id`, `observed_at`, `run`, `run_sha256`, `environment`, `environment_sha256`, and `results`. IDs, mechanism versions and environment IDs must be nonblank strings; `observed_at` must be a timezone-aware ISO timestamp. `run` must exactly bind `phase_id`, `generation_id`, `participant_id`, `brief_id`, `run_index`, thread ID, prompt/package/output hashes and `network_mode: "disabled"`. Environment records require the exact allowlisted enforcement mechanism: `linux_network_namespace`, `macos_sandbox_exec`, or `freebsd_jail`. Egress results require attempted/denied `outbound_model_tool_egress`, `web_search`, and `web_fetch`; control-plane results require attempted/available `thread_spawn_result` and `tool_transport`. Every result allows only `attempted`, `outcome`, and `evidence`; evidence must be `{type: "text", content: <nonblank captured output>}`—booleans, truthy substitutions, missing fields, contradictory outcomes and unknown fields are invalid. Probe files must have different paths and matching environment bindings. These records substantiate real external enforcement; a runner-written assertion cannot create it.

`run.py` does not provide a sandbox and has no model control plane to preserve. If the external executor cannot supply a real mechanism that preserves River thread/tool transport while denying model/tool egress, web search, and web fetch, it must record `blocked_environment` with the reason instead of generating an offline claim. The full gate then cannot pass.

The helper itself has no AI/model runtime dependency. Optional real capture depends on Python Playwright plus Chromium; schema/lifecycle/aggregation/dependency tests do not require it. Existing rival availability, model execution, captured visual evidence, sandbox enforcement, independent QA, and final acceptance are outside this tool's claim. Do not infer a passing evaluation from successful helper tests.

## Focused local validation

```sh
python -B -m unittest tests.test_design_eval -v
python -B -m unittest discover -s tests -v
python -m py_compile skills/helix-design/evals/run.py tests/test_design_eval.py
```

The unit fixtures are temporary synthetic data used to test validators and failure paths; they are not benchmark outputs and are never written to evaluation result directories. One test drives the actual helper lifecycle through final validate → score → gate with 90 synthetic outputs, 180 base metric judgments, 240 pairwise judgments, 30 traces/audits, and one type-conformant synthetic offline fixture. This proves only that the implementation path is structurally executable. It executes no model, judge, auditor, or sandbox probe and is not a real full evaluation or real offline-enforcement pass.
