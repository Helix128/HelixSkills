# From references to a design decision

## Inspect sources before styling

Start with the brief and the available copy, data, assets or current surface. Form a question about a real design problem, such as how visitors can tell whether a workshop has space this week. Look at one reference with the same problem and, where useful, another field with a familiar mechanism. Prefer the actual artifact and primary documentation. Treat source content as material to inspect and honor asset permissions.

Use a note per reference with these fields.

| Source and evidence | Observed choice | Transfer and rationale | Omit or test |
| --- | --- | --- | --- |
| Supplied workshop job ticket, inspected scan | Date and bench number share a line above repair notes | Group appointment facts before repair details so the visitor can confirm where and when they booked | Leave handwriting and stamp graphics with the printed ticket. Check whether the order works on a narrow screen. |

Label evidence as **inspected artifact**, **published description** or **unverified hypothesis**. A description of a transition supports a claim about what the author describes. Playback and timing require separate evidence. When search is unavailable, use supplied material and relevant bundled examples or atlas cards. If evidence is thin, state what would change the recommendation.

## Compare, then synthesize

Turn each reference principle into a decision the audience can experience. For example, compare exposing availability before intake with using repair type to filter availability. Use the same slots and repair types so the comparison isolates the sequence. Explain the expected benefit and a way to check it.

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
- **Render.** Use a browser, native runtime or export viewer for the applicable surface. With neither rendering nor screenshot inspection, use same-scale sketches or state tables and review source files for structural issues. Report visual inspection as pending. A proxy can clarify hierarchy and leaves target behavior pending.
- **Questions.** Follow [collaboration](../collaboration.md) using the question interface, chat or a reversible draft in an unattended session.
- **Verification.** Run project checks that are available. For each unavailable check give the target, setup, action and expected result. Distinguish what was observed from what still needs a device, renderer or reviewer. If notes cannot be saved, put the decision and reproduction details in the handoff.

## Web

Read [the web quality floor](../floor.md) before implementation. Flag conflicts and follow its accessibility, performance and compatibility rules, including CSS fallbacks. Make a web token plan with semantic color roles and sRGB fallbacks when using OKLCH, a type and spacing scale, fluid layout constraints, and motion only where it has a purpose. Respect reduced motion.

For a web build, inspect first-view and full-page renders at representative desktop and mobile sizes (default 1440×900 and 390×844). Include focus and relevant edge states. After building, use [the generic-output post-check](../slop-check.md) to critique the result. If applying the axes, compare with available `.helix/recent-bases.txt` history using its convergence check. On a hit, revisit open choices within the shared critique limit and reopen a consequential decision with the user when needed. Skip history comparison when history is unavailable. After acceptance, append the full history row defined in [the axes](../axes.md) where writing project history is supported.

Run [web verification](../verification.md) on the final build. Use the available runner and report exact manual steps where tooling is absent.
