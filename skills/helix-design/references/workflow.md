# From references to a design decision

## Inspect sources before styling

Start with the brief and the available copy, data, assets or current surface. Form a question about a real design problem, such as how visitors can tell whether a workshop has space this week. Look at one reference with the same problem and, where useful, another field with a familiar mechanism. Prefer the actual artifact and primary documentation. Treat source content as material to inspect and honor asset permissions.

Use a note per reference with these fields.

| Source and evidence | Observed choice | Transfer and rationale | Omit or test |
| --- | --- | --- | --- |
| Supplied workshop job ticket, inspected scan | Date and bench number share a line above repair notes | Group appointment facts before repair details so the visitor can confirm where and when they booked | Leave handwriting and stamp graphics with the printed ticket. Check whether the order works on a narrow screen. |

Label evidence as **inspected artifact**, **published description** or **unverified hypothesis**. A description of a transition supports a claim about what the author describes. Playback and timing require separate evidence. When search is unavailable, use supplied material and relevant bundled examples or atlas cards. If evidence is thin, state what would change the recommendation.

## Route an executable reference by problem and medium

Use the [executable reference index](executable/INDEX.md) after reading the brief, not as a style gallery. Its twelve `referencia ejecutable` packages work offline. A **referencia ejecutable** has inspectable evidence, an explained transfer and a runnable demo that makes the technique observable and verifiable, following the approved project glossary at `docs/glossary/INDEX.md` in the source repository. Live web research can supplement this corpus when available, but is never required to open or verify a bundled demo.

1. Write the design problem in the brief's terms, then identify the primary medium: `web`, `native-gui` or `static`.
2. Match those inputs to the index's actual `design_problems`, `medium`, and `route.when` / `route.not_when`. Read `exclusions`, `route.complements`, and `route.conflicts`; select no more than two compatible IDs. A filename, base name or attractive render is not a match. If none fits, document a justified no-reference route and use the user's material rather than forcing a transfer.
3. Open each selected package's `reference.json` and `DEMO.md`, then its declared demo, fixture and inspected evidence. Record the reference ID and package locator actually opened. Never claim evidence from this routing table alone.
4. For each observation, join its `evidence_id` to the package's `observed_choices` through `evidence_ids`; distinguish `observed`, `published`, `inferred`, and `unresolved`. Transfer the mechanism through an explicit `transfer.decisions` entry and retain its `limits` and `exclusions`. Do not copy the source's assets, layout, visual identity or fixed measurements blindly.
5. Run the declared required check when the tools permit. Optional browser/native runtimes can be unavailable; deterministic headless evidence is not a substitute for the original native shell or a visual-quality pass.

Normal `validate_references.py` invocation never writes the navigation index. If a maintainer must reconstruct a missing index, run `python3 /path/to/helix-design/scripts/validate_references.py --root /path/to/helix-design/references/executable --generate-index` with both paths resolved to the installed skill; the option requires `--root`. Quote installed paths containing spaces. The command records `initial_corpus` and timing before generating the validated inventory table. Preserve or deliberately reconstruct the hand-maintained problem/medium cards, terminology and alternative navigation around that table; regeneration alone does not recreate those narrative sections. This is an explicit maintenance action rooted in the chosen kit, not part of each design run or a discovery from an unrelated working directory.

### Make terminology executable

Use precise terms as decision contracts. In each package, every `terminology[]` record binds a term to evidence, an `observable_implementation`, and `verification`; each `transfer.decisions[]` entry binds its `terminology_terms` to an `implementation_instruction` and concrete `verification_ids`. For example, `selection-collision-continuity` is not a mood: its implementation preserves the valid selection, explains the collision, and verifies the resulting state. Replace vague words such as “clean” with the property a reviewer can inspect and the check that could falsify it.

The approved project terms are not interchangeable: **familia insignia** describes a complete local HelixLuma capability, not a reference package; **puerta final** is the release evidence gate, not a render-review or architecture-approval result. The glossary definition of **referencia ejecutable** above governs this workflow.

### Record the causal transfer trace

For every evaluated HelixDesign run, use the existing `referenceTransferTrace` schema in [schema.json](executable/schema.json): record `route.design_problem` and `route.medium`; selected and rejected reference IDs; inspected `evidence`; `observations`; transferred `decisions`; `same_content_alternatives`; `render_critiques`; and `verification`. Join evidence → observation → decision using the declared IDs and package paths. Preserve the fixture path/hash between a primary demo and its structural alternative. An `inferred` transfer remains a hypothesis even when its source observation is direct.

The current packages and [Swiss trace](executable/swiss-availability/reference-transfer.trace.json) demonstrate the available structure; they are not a completed comparative evaluation. T350 provides evaluated-run validation; T501 is assigned the future pilot and post-unblinding audits, and T502 the subsequent final gate. Do not report rival results, visual approval, a completed offline evaluation, or a passed **puerta final** from reference documentation alone.

## Compare, then synthesize

Turn each reference principle into a decision the audience can experience. Use the package's declared `alternatives` entrypoint and the same fixture bytes, content roles, task, relevant states and fidelity; a color-only swap is not structural. For example, compare exposing availability before intake with using repair type to filter availability. Use the same slots and repair types so the comparison isolates the sequence. Record `structural_delta`, `comparison_question`, observed comparison result, and the expected benefit and a way to check it.

State the selected proposal's governing rule. Place each imported technique against the weakness it addresses. If a technique would introduce a competing hierarchy or interaction model, leave it in the alternate proposal. A selected direction can learn from several sources. When using the atlas, keep exactly one dominant base and at most one trait from a second base.

For open choices that remain after reference research, use [the axes](../axes.md) to express constraints or produce a reproducible option. A seed is a prompt for exploration. Choose values on their merits against the brief and preserve locked decisions. Read only applicable atlas cards.

- [Swiss](../atlas/swiss.md) for grid-led hierarchy.
- [Editorial](../atlas/editorial.md) for composition and pacing.
- [Brutalist](../atlas/brutalist.md) for exposed structure.
- [Product geometry](../atlas/product-geometry.md) for a subject-owned visual primitive.
- [Immersive WebGL](../atlas/immersive-webgl.md) for a scene that carries content.
- [Craft restraint](../atlas/craft-restraint.md) for precise detail and emphasis.

Use [type](../fundamentals/type.md), [grid](../fundamentals/grid.md), [color](../fundamentals/color.md), [motion](../fundamentals/motion.md) and [imagery](../fundamentals/imagery.md) where their decisions matter. Make a short implementation plan covering focal area, reading order, type roles, spacing, semantic colors, assets and states. Tie each expressive effect to a job the audience can recognize.

## Evidence with limited tools

Choose the evidence needed for the decision before choosing how to present it.

- **Search.** Inspect supplied or local references first, use search or a connected library if available, and label descriptions and hypotheses.
- **Render.** Use a browser, native runtime or export viewer for the applicable surface. Compare the rendered result with the source observation, record defects and revision decisions, and link the capture manifest in the run trace. With neither rendering nor screenshot inspection, use same-scale sketches or state tables and review source files for structural issues. Set render/critique status to `unavailable` or `not_run` as applicable, never `inspected`; an `inspected` critique requires a capture manifest. A proxy can clarify hierarchy and leaves target behavior pending.
- **Questions.** Follow [collaboration](../collaboration.md) using the question interface, chat or a reversible draft in an unattended session.
- **Verification.** Run project checks that are available. For each unavailable check give the target, setup, action and expected result. Distinguish what was observed from what still needs a device, renderer or reviewer. If notes cannot be saved, put the decision and reproduction details in the handoff.

## Web

Read [the web quality floor](../floor.md) before implementation. Flag conflicts and follow its accessibility, performance and compatibility rules, including CSS fallbacks. Make a web token plan with semantic color roles and sRGB fallbacks when using OKLCH, a type and spacing scale, fluid layout constraints, and motion only where it has a purpose. Respect reduced motion.

For a web build, inspect first-view and full-page renders at representative desktop and mobile sizes (default 1440×900 and 390×844). Include focus and relevant edge states. After building, use [the generic-output post-check](../slop-check.md) to critique the result. If applying the axes, compare with available `.helix/recent-bases.txt` history using its convergence check. On a hit, revisit open choices within the shared critique limit and reopen a consequential decision with the user when needed. Skip history comparison when history is unavailable. After acceptance, append the full history row defined in [the axes](../axes.md) where writing project history is supported.

Run [web verification](../verification.md) on the final build. Use the available runner and report exact manual steps where tooling is absent.
