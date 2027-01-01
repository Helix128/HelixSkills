# Wave 1 — Hardening Design and local Luma families

## Outcome at handoff

**63/88 Hypercoop tasks completed; active work remains. This is not a completed suite or a public/default deployment.**

### Independently reviewed and integrated

- **T306 — Craft Restraint:** merge `e157ffa8a320e4d8245ba34446c1440c528049a4`. Entry/Text focus, caret and selection survive undo/redo; long-label viewport tracks actual end without forcing middle caret to End. Native X11 and static Craft evidence inspected by independent reviewer. Complete literal discovery passed before merge. Earlier GUI/private-display run failed with timeouts and the inherited optional-GUI issue; the successful integration used explicit offline mode and did not pretend native unavailable probes had run again.
- **T404 — Print:** merge `4b824d2df4e30804b0add550b327cc1d379f53dc` as reported by Hypercoop. Independent numeric/alpha, duotone, riso-overprint, halftone, negative CLI and three visual fixture families verified. All work is CPU/CLI and leaves legacy external catalog policy intact. Moiré preview is disclosed, not denied.
- **T403 — Grain/paper:** merge `28b5f29614e9313c83addf7c6a9c9cd63cb7a827`. A separate a-priori neutral calibration source (65536 pixels, no clipping) replaces the mixed-metric calibration, while the original noisy image and legitimate clipping remain unchanged. Literal T201 was preserved by the principal's choice. Independent mean/RMS/PCG64 reconstruction, valid PNG repeat, actual strain/opt-in test and visual inspection passed. No algorithm or original-output regression was introduced by changing this calibration.
- **T406 — Structural stylization:** merge `acece32551ffdf0a7870bf386cb83a9df8a03b4d`. Independent bilateral OKLab, L-only quantization, original Sobel, identity, protected glyph/eye, hidden RGB, installed CLI and source comparison passed. Raw full suite was 243 total = 237 pass + 1 inherited Design/GUI failure + 5 skips. The earlier incidental arithmetic of 238 passes was corrected by the reviewer. Stylize 2 MP stress was not executed; no GPU claim or universal artistic-fidelity claim.

### Completed task work pending closure

**T305:** accepted at `5eb453f6303932998767a94589012c54a0202fd1` after explicitly authorized additional lifecycle repair. Fresh independent QA `b1371211` passed six real lifecycle probes and two full 225-test discovery runs, plus 8/8 CLI verifications and package immutability. Integrated cleanly at `d98e3e03ec643554b054976a3408d5a0bb60afe1`. Complete merged testing is still required before non-forced release and subsequent claim/complete; **do not count it completed based on source merge alone.** Preserved at `/home/usuario/Proyectos/Otros/HelixSkills-recovery/T305/`, with independent worktree, complete-history bundle, pre-release QA state and raw independent proof/browsable logs. Full recovery ledger: `.hypercoop/artifacts/T305-recovery.md`.

## Current independent work

- **T405:** `bea626d9a07c2ad4802113a5937ff49842d4fff8` adds actual PNG IHDR signature/CRC, 8-bit depth and color-type checks without changing valid algorithms. Fresh verifier `fb530413-2641-4688-9697-dafc0941bdd8`.
- **T407:** `804fee7b01105266a872c3b30255545528cd1838` adds opt-in bounded subpixel AA to flow, with original one-sample compatibility. Fresh verifier `acd5e252-6a60-4fc7-a62f-b3f840ba343d` must expressly check PRO-02 mandatory legibility and numerical subpixel math; the original numeric-only pass did not satisfy required visual spacing.
- **T412:** new approved scalar aperture helper worker `09f5caa9-08d9-4874-9de7-5c848548b961`, own worktree/branch. Research and test a smooth deterministic CPU aperture while preserving canonical compatibility and RGBA transfer. No WGSL/GPU assertion, no public bokeh-CLI claim until T402 consumes it.
- **T305 recovered QA history:** original resolver rejection of `escalated` was diagnosed in actual Rust source; `release_task` removes the local record after Git cleanup, hence the full preservation-first plan. No `--force` is used for this preservation/closure route.

## Decisions and boundaries

- Principal approval for aperture investigation/improvement: Needs you `64cc414a-6ff2-4268-adbb-d20ae67c0951`.
- Principal approval for limited shared-PNG-loader correction: Needs you `fa17d1e7-51d8-431d-8f7e-2aba3868b01e` and identical form `31f56fdd-9c9b-4cc8-93f2-1d3b0629627b`.
- Contract scope changes are approved with strict validation and recorded in commit `8c1873b3cf4c94e20116e7c50a0c540a2bbe826d`.
- For this session, technical alternatives are chosen directly by the Chief of Staff, but independent QA and mandatory gates remain authoritative.
- No default-branch merge, pull-request merge, production, external client, manual editor, new GUI automation tool or hidden runtime/hardware action. Shader/GPU availability is reported, not fabricated.
- Writing workers own their own non-default worktrees and branches. Common-library edits stay within explicit approved ownership.
- No deletion or reclassification of the historical external-effect catalogue. No new skills are added in this core-hardening wave; original 12-design-reference plan remains the boundary.
- Temporary stress tests and optional runtime availability are reported explicitly, never turned into silently passed tests.

## Any test gates to reopen

- Shared optional-GUI design-reference checks have intermittent focus/display failures under shared/concurrent environments. They have been reproduced on parent trees; this is not a blanket all-green statement, nor proof that all environments succeed. Preserve natural unavailable states and actual X11/browser proof independently. Do not increase timeouts or remove tests merely to make a gate pass.
- Real GUI/validation commands can leave process-group cleanup obligations on timeout. T305 has focused lifecycle tests; shared-validator risk must be diagnosed in its own boundary if reproduced.
- Validated families do not yet boil down to a corpus-complete, standalone flagship suite. Final image/comparison/evaluation and install steps remain.

## Next actions

1. Finish integrated T305 tests, release it without force only if the preserved commit is an ancestor, reclaim and register original independent QA/current integrated verification, then run `complete` with the full discovered test suite. Preserve the raw previous history, not a fabricated clean past.
2. Read T405/T407 fresh QA. Correct reproduced defects inside existing claims where possible, without inventing new parallel owners. After a PASS, integrate one at a time with full discovery and skipped/optional checks identified.
3. Complete and independently verify T412's numerical/visual helper and feed it into T402 with a deterministic smooth aperture, exact focal-code semantics and corrected negative CLI paths. Do not erase required canonical compatibility.
4. Once ready dependencies really exist, continue tightly owned T340 reference index/routing and T408 visual review collection. Do not trigger them based on manual merge state alone.
5. Add the confirmed glossary/install checks, execute the pilot visual comparison stage, integrate corrections revealed there, and require full comparison and no-loss gate at T502. Include explicit limitations of skipped optional performance/runtime checks rather than calling them coverage.
