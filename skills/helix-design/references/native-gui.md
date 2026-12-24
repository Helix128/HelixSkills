# Native GUI

## Start with the user's task and platform

Read the target platform's interface guidance and the existing navigation, shortcuts, window behavior and supported input methods. Find the object the user works on and the smallest change they repeat. Decide what must stay visible before, during and after that change. Use native controls or accessible equivalents and keep established menu, focus, input and window conventions. See [Apple's macOS guidance](https://developer.apple.com/design/human-interface-guidelines/designing-for-macos/) and [Android Material 3](https://developer.android.com/develop/ui/compose/designsystems/material3) where applicable.

Test the structure with the densest realistic data and smallest supported window. Use a persistent inspector if users repeatedly compare a selection with its attributes. Consider an on-demand editor for a focused task that needs space. Name where each version keeps selection, status and an unfinished edit when the user switches views. For reference, Krita's manual describes an overview used for navigation. Transfer the detail-and-context relationship and provide a keyboard path alongside dragging. [Krita Overview](https://docs.krita.org/en/reference_manual/dockers/overview.html)

Use the [craft guide](craft.md) when choosing materials or animation. Reserve expressive treatment for operations that benefit from it. Keep selected, focused, disabled, unavailable and busy states distinguishable, including under system appearance and accessibility settings.

## Learn from game UI

For each cue ask whether it belongs in the fictional world and whether it is rendered in world space. Use the answer to decide its placement, how quickly it is read and who can perceive it.

| Placement | Role and original example |
| --- | --- |
| Diegetic | A world-space instrument characters can use, such as a dial on a fictional submersible. Keep it readable at the expected angle and distance. |
| Non-diegetic | A screen-space indicator for the player, such as a persistent oxygen readout. Use it where information must be available immediately. |
| Spatial | A world-space cue for the player outside the character's experience, such as a route marker over a hatch. Give it a usable screen-space equivalent if occlusion can hide it. |
| Meta | A screen-space expression of an in-world condition, such as condensation at the screen edge. Provide a separate readable cue for critical information. |

Homodiegetic and heterodiegetic describe whether the narrator participates in the story. For UI, describe placement and character awareness directly. Outside games, use this analysis to distinguish feedback attached to the object from persistent interface status. [Beyond the HUD](https://publications.lib.chalmers.se/records/fulltext/111921.pdf) · [Living Handbook of Narratology](https://www-archiv.fdm.uni-hamburg.de/lhn/node/32.html)

- **Nintendo, Zelda.** The designer describes reducing ornament to preserve important cues and using an existing warp wait to orient players to the destination. Transfer this to a quiet workspace with persistent critical status. An unavoidable load can show what is loading and what remains available. [Nintendo designer account](https://www.nintendo.co.jp/jobs/keyword/150.html)
- **Atlus, Persona.** The developers describe pose changes for different menu selections and preserving responsive navigation. Transfer the idea of making a selection legible through a consistent state change. Let the update track rapid input and keep type and focus readable. Develop the movement and composition around the current task. [Developer interview](https://www.famitsu.com/news/202311/29325647.html)

## Verify on the target runtime

- Run the normal app build and existing tests, then open the actual app or target simulator. Inspect the minimum window, typical window and display scaling or text-size changes. Check relevant system appearances.
- Execute the main task with realistic test data. Check focus order, keyboard and assistive input, native menu shortcuts, visible and announced statuses, and relevant undo, failure or recovery. Verify that resizing, navigating back or switching focus preserves state as intended.
- Inspect reduced motion and solid material modes when used. Check responsive input during repeated actions and measure performance if the design introduces a budget or risk.
- If only a mock or proxy can be inspected, give the target OS, app build, fixture, interaction and expected result for each pending check. Record simulation separately from physical device testing.
