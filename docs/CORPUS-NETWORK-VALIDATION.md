# Corpus and network validation evidence

These are measured artifacts from the Chief's integration branch after the independently reviewed T305 source was merged. They are **not a claim that T305 is administratively complete** or that the final flagship suite has passed all future quality gates.

## Completed corpus validation

Artifact: `/home/usuario/helix-validator-timing.AvBYzi/complete-report.json`

SHA-256: `78505e5e813abf001c5f115c13d1cbe45c7e318a23453fecd379faffacb19288`

Actual result under the repository-wide serialized full-validation lock:

- `state = pass`; no global or per-package errors.
- `coverage.state = pass`, `ready = 12`.
- Six bases, each with two references; web/native-gui/static media each have four.
- Native/headless pairs: `brutalist-diagnostic`, `craft-annotation`, `immersive-controller`, `product-geometry-instrument`.
- The exact current twelve reference IDs are those expected in the architecture corpus.
- `INDEX.md` remains absent. `validate_references.py` line 1024 et seq and line 1049 et seq show that `INDEX.md` is created only by explicit `--generate-index`; `--complete` enforces the forward-compatible architecture gate, never implicit index creation.

The command used and the actual option order were `flock -w 1800 "$LOCK" ...`, not the earlier incorrect argument order. Runtime subprocess timeouts were not increased. This distinguishes real concurrent-runtime timeouts from a conceptual codegen mistake. Previously observed over-90-second calls under multiple full validators became valid after serializing this heavy GUI/runtime validation.

## Verified offline proof

Artifact: `/home/usuario/helix-network-proof.O5SjJq/offline.json`

SHA-256: `ec679cb37ee7de676c5eadc5ea30d811acb845c28e248f1c47441831afb4fc01`

Real `unshare -Urn` namespace evidence, with the inherited pre-isolation descriptor checked by `stat`, `fstat` and `readlink`:

- `status = verified`, pre- and post-isolation network-namespace inode IDs differ.
- Direct numeric HTTP target `192.0.2.1` (no DNS) returned the planned denial `ENETUNREACH (101)`.
- Sentinel `result = pass`, `offline_proof = proven`; this expected network-denial error is not a successful remote service call.
- Browser/GUI optional checks that could not run in that isolated environment are explicitly `unavailable`, not `pass`.

`not_proven` from the completed-corpus-only run was merely the absence of the explicit network-sentinel field; the separately executed sentinel above is the actual offline proof. No unsupported claim of common/native availability has been substituted for that proof.

## Implications for the in-progress T305 guard

- Before having the twelve references, some tests asserted the incomplete corpus failure by construction. With all twelve and actual checks passing, completed architecture status is `pass`, without implicit index creation. Tests must preserve explicit partial/malformed/unavailable/error failures while accepting this completed, evidenced corpus state.
- Keep per-command budgets and the fail-closed post-probe semantics of T411. Serialize heavy whole-suite calls through `$(git rev-parse --git-common-dir)/helixskills-full-validation.lock`; do not increase internal command timeouts.
- Lifecycle hardening must use exact owned process groups and bounded termination/reaping rather than blanket kills or deleting process/GUI evidence. Original independently verified packages remain unmodified unless a demonstrated defect requires the approved scoped repair.
- Do not confuse expected negative schema/API/sentinel results with actual process failure; read return codes, structured reports and execution counts.

Links: [`T305 recovery`](./T305-recovery.md), [`wave-1 handoff`](../handoff/wave-1.md).
