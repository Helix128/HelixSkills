# T305 — Escalation recovery and evidence preservation

## Status

- Original task was `escalated` after earlier QA failures; `record-qa` and `claim` reject that status by the actual Rust CLI implementation.
- Diego explicitly authorized a bounded additional lifecycle correction and fresh independent QA in Needs you `2266cead-bc5a-4bfd-8cfa-b03dea0f4740`.
- Current request 2027-01-01: for this session, technical alternatives are chosen by the Chief of Staff rather than asking additional implementation questions. No gates or QA are skipped.
- The completed correction is `5eb453f6303932998767a94589012c54a0202fd1`, on `hc/t305` (also pushed).
- Independent reviewer `b1371211-dc78-4a33-8260-48af5e516ae2` returned **PASS / READY** with its own `/proc`/`ps` probes, including after-boot, pre-start, normal success, intentional failure, held-pipe/wrapper race, and TERM-ignoring child requiring KILL.
- Reported focused cases: 6/6. Two full literal discovery runs: 225 tests, four expected skips, exit 0 each. CLI verifiers: 8/8. Package contents remain identical to `0abd2db`.

## Preservation before any task release

Location: `/home/usuario/Proyectos/Otros/HelixSkills-recovery/T305/`

- `worktree/`: independent Git worktree detached at the exact accepted source `5eb453f`.
- `t305-approved.bundle`: complete-history Git bundle, verified with `git bundle verify`.
- `task-state-before-release.json`: full pre-release task state and QA history, not a summary-only substitute.
- `qa/`: independent reviewer proof index, lifecycle evidence, full test logs and visual captures.
- Original source SHA and clean-tree state were asserted before preservation.

These artifacts preserve the rejected reports, approved additional fix and independent review history even when Hypercoop removes its local task record as implemented by `state::release_task`.

## Integration before release

- `hc/t305` was merged cleanly with `--no-ff` into this Chief's non-default integration branch after the independent PASS and explicit additional correction authorization.
- Preserved integration commit: `d98e3e03ec643554b054976a3408d5a0bb60afe1` (base `acece32551ffdf0a7870bf386cb83a9df8a03b4d`).
- Diff: 54 files; original two immersive reference packages plus lifecycle test regressions. No merge conflict.
- This merge is not an independent claim that the task completed: Hypercoop still requires the integrated tests and explicit normal release/claim/QA closing sequence.

## Required next gates

1. Run the complete literal `python -B -m unittest discover -s tests -v` against this integrated tree, with explicit offline environment if relevant. Read real process exit and raw totals; do not infer test health from intentional negative diagnostic text.
2. If and only if that passes, verify `5eb453f` is an ancestor of the integrated HEAD. Use **non-forced** `hypercoop release T305 --json`. Its source implementation checks ancestry before removing the worktree/branch and then deletes the local task record. Never use `--force` merely to discard these commits.
3. Treat the local QA-record deletion as expected: the independent raw record is preserved above; do not silently replace the previous history with a fabricated single pass. Reclaim T305 and register the already executed independent PASS against the identical source diff and actual integrated checks. The report must link this recovery ledger and archive, not falsely imply another QA run happened.
4. Run `hypercoop complete T305 --test-cmd 'python -B -m unittest discover -s tests -v'` under the same explicit environment. Do not merge/announce completed status if it fails. Inspect any failed artifact or timeout rather than changing thresholds or treating negative console output as product failure.
5. Only then proceed to the now-dependent design corpus/indexing task. Complete corpus behavior must be checked, not assumed from per-package QA.

## Requirements kept

No default-branch merge, pull-request merge, production or external client was used. The arbitrary global process kill and forced commit deletion approaches were rejected. Native X11/browser evidence is genuine; any unavailable probes during offline integration must be reported as unavailable rather than executed.
