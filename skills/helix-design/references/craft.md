# Color, animation and materials

Read the parts that solve a problem in the brief. Prototype the effect on actual content and the busiest relevant state.

## Color in context

Albers's color exercises show why a swatch changes character with its neighbors. Compare colors at the sizes and on the grounds where they'll appear. Start with semantic pairs such as ink on paper, selected item on selected surface, and warning icon and text on warning background. Use lightness and area to set hierarchy before adding saturation. Assign color from the subject where it supports the roles. A safety-orange trace from a tool can identify the active step, while text and a position cue carry status independently. Check contrast for the actual foreground/background pairs, including alternate themes and states, against applicable criteria. Proof printed colors on the target stock when possible. [Yale on Interaction of Color](https://whc.yale.edu/interaction-of-color-by-josef-albers) · [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Animation as state and feedback

The twelve principles come from character animation. These transfers are design hypotheses to test in the intended medium. [Arlington Museum of Art](https://arlingtonmuseum.org/explore-more/the-twelve-principles-of-animation)

| Principle | Application to an interface or visual sequence |
| --- | --- |
| Squash and stretch | A flexible object can compress to acknowledge contact. Keep the hit area and labels stable. |
| Anticipation | Preview the destination during a drag when release commits a meaningful change. |
| Staging | Reveal the consequence near the initiating control and suppress competing motion. |
| Straight-ahead action and pose-to-pose | Sketch continuous gesture feedback as a sequence. Specify start, intermediate and end states first for a deterministic transition. |
| Follow-through and overlapping action | Let a secondary detail settle after the primary object, with the new state already available. |
| Slow in and slow out | Ease a moving object's arrival to make the destination readable. Tune frequent feedback for rapid input. |
| Arcs | Use a curved path if it expresses a hinge or natural gesture. Check whether a direct path tracks the change more clearly. |
| Secondary action | Let a counter or marker support the primary change. Keep it subordinate. |
| Timing | Match feedback to the action. Make the result apparent promptly and allow a new input to interrupt the transition. |
| Exaggeration | Strengthen a meaningful change in scale or emphasis where it might otherwise be overlooked. |
| Solid drawing | Preserve the object's proportions, orientation and layering as it moves. |
| Appeal | Give the action a clear rhythm and endpoint consistent with the subject and the audience's pace. |

Design the stable states first. For a waveform annotation, the pin should appear immediately at the saved timestamp. A brief highlight may help locate it. Under reduced motion, show the pin and focus state immediately with a static emphasis. Test repeated input, interruption and completion, including keyboard and assistive input where relevant.

## Material roles and familiar actions

- **Material Design.** Google’s system defines roles for colors, surfaces, type and component states. Start with the existing toolkit and preserve platform conventions. Assign a role first, such as selected, raised or unavailable, then inspect its foreground, background and state treatments across themes. [Android Material 3](https://developer.android.com/develop/ui/compose/designsystems/material3)
- **Skeuomorphism.** Borrow a familiar affordance when its digital action follows the same mapping. A visible-area rectangle inside a full-recording overview can pan the detail view. Give the rectangle a clear boundary and provide a keyboard or control alternative. Test whether users predict what it does. [Krita Overview](https://docs.krita.org/en/reference_manual/dockers/overview.html)
- **Translucent materials and glassmorphism.** Use translucency where the layer must retain spatial context from below. Check text, icons and focus on the most difficult backgrounds. Supply a solid treatment for reduced transparency or unsupported environments. Use target-platform materials where appropriate. Windows Mica is an example of an opaque base window material with a fallback. [Apple materials](https://developer.apple.com/design/human-interface-guidelines/materials/) · [Microsoft Mica](https://learn.microsoft.com/en-us/windows/apps/design/style/mica)
