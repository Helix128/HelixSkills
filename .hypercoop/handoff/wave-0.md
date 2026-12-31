# Wave 0 handoff — HelixSkills production upgrade

## Outcome

The three research tasks are complete with independent QA and are integrated on `chief/formidable-skills-suite`:

| Task | Integrated artifact | Accepted revision | Independent verdict |
| --- | --- | --- | --- |
| T200 | `.hypercoop/artifacts/T200.md` | `d5b9036cd80b828db5caabbc0c18ac1219bc1f52` | PASS: 12 candidates/two per base/four per medium, native shells, provenance and regular offline selector semantics. |
| T201 | `.hypercoop/artifacts/T201.md` | `cd3885dedeed036405c7d9c2d59001e7e45d4a35` | PASS: 8 local families, 17 flagship IDs and 24 licensed/procedural fixtures with coherent algorithms and numerical contracts. |
| T202 | `.hypercoop/artifacts/T202.md` | `bdf6bfa4cea67cb4a3a991281a3b286907550770` | PASS: complete River evaluation protocol, blind independent judging, transfer audits, corrections and fail-closed gate. |

Hypercoop: **49/85 completed**. T300, T350 and T400 are ready/claimed for the next stage.

## Review history and decisions

- Each artifact was corrected by its original worker, stepped up on QA `step_up`, and re-reviewed independently. Implementation was withheld until these passes.
- T200 exhausted three QA attempts before its last residual index issue. The user explicitly authorized one additional correction and QA in `a465bcfa-0aee-4923-b121-b48fa9bdf865`. Before `hypercoop release T200` reset its local counter, the three-failure record was preserved in brief `4124ae7c-83d8-45b0-a056-0ea1fca7d91d`. The final two-line correction passed.
- Full Design totals are 90 outputs with HelixDesign + frontend-design + impeccable, and 120 only with an identifiable pinned Taste Skill installed. Pilot totals are 6/8. Pilot verdicts are diagnostic, not full verdicts.
- All four native-GUI candidates require original native shells and pinned entrypoints/dependencies in addition to deterministic headless cores. A missing native capture may be unavailable, never a fake pass.
- Offline evaluation designates exactly one regular HelixDesign run per phase with `run_index <= expected_counts.runs_per_brief` (pilot 1, full 3). No extra audit-only run or parallel evidence tree counts. Ordinary network is enabled; other disabled records are violations.

## Risks and limits

- No verified sandbox is currently registered that preserves River's control plane while denying model/tool egress. Consequently any offline claim is `blocked_environment` and the final evaluation cannot pass until real enforcement and probes exist. Prompt-only network restrictions are not evidence.
- Native GUI, GPU, some browser/client and physical-print checks remain separate runtime evidence. Headless checks do not replace them.
- Rival runs and visual Luma fixtures have not yet been generated or judged. Research PASS is not model-quality acceptance.
- The existing external Luma catalog and its dependency policy remain unchanged. New effects live separately under `scripts/flagship/`.
- Integration contains completed task-status edits in `docs/TASKS.md` and this handoff; local `.hypercoop/tasks/` remains claim/QA runtime state.

## Next steps

1. T350 implements evaluation helpers from T202 without running models or simulating offline evidence. Worker: `6f7cef11` on `hc/t350`.
2. T400 implements flagship registry/common optics and three inspected local fixtures from T201. Worker: `65ee18ef` on `hc/t400`.
3. T300 implements the executable-reference schema, validator/index generator and first Swiss runnable reference from T200. It may start now that T200 is integrated.
4. Each implementation requires actual diff/test/artifact review, fresh independent QA, `record-qa` and sequential integration. Preserve failing worktrees and return findings to the same worker unless `step_up` applies.
5. Do not start the pilot/final model gate without a real offline sandbox. Do not deploy, merge a PR or push a default branch without the principal.

Baseline before the upgrade: 54 tests passed, with wgpu/GPU, OpenCV and Playwright Python skipped. New implementation must preserve those tests and report every optional skip accurately.
