# Worked examples

Each example uses a fictional fixture as if it were supplied by the client. It demonstrates the decision, implementation and verification plan. The images show the selected directions at preview fidelity. Use the verification steps when implementing the brief.

## Web — community repair bench

![Wide Cedar Workshop booking page with an appointment selected and a bring-with-you panel](../assets/repair-bench.png)

*Selected direction with availability first and eligibility visible beside each time.*

**Brief and material.** Cedar Workshop needs residents on phones to book a 30-minute session and know what to bring. The fixture has two repair types, Lamp and Small appliance. Lamp has Saturday 10:00 and 11:30. Small appliance has Saturday 11:30. There is one volunteer bench and a per-item limit of one booking. The workshop's job ticket puts date, bench and item above a notes area. Use the actual availability as the first-view asset and the ticket as the source of the confirmation hierarchy.

**References before style.** An inspected ticket would show appointment facts grouped in the top line. Transfer that grouping without the handwriting or rubber-stamp treatment. The GOV.UK documented pattern puts a chance to change answers before submission. Use it to correct the repair type or slot without retyping the rest. Keep the workshop's own visual identity. For an offline executable route, match `availability-comparison` + `web` to [`swiss-availability`](executable/swiss-availability/DEMO.md), inspect its metadata and fixture, and compare its primary demo with the same-content [`day-led-sections`](executable/swiss-availability/demo/day-grouped.html) alternative. That bundled evidence supplements this example; it is not proof that this booking build has passed a browser or comparative evaluation. [GOV.UK check answers](https://design-system.service.gov.uk/patterns/check-answers/)

**Compare at the same fidelity.** Sketch both at 390 and 1440 pixels, using the same title, slot inventory, type names, confirmation copy and unavailable state.

| A · Appointment first | B · Repair first |
| --- | --- |
| The first panel lists 10:00 and 11:30 with eligible repair types beside each slot. Selecting a row advances to type and contact details. | The first panel groups the same inventory under Lamp and Small appliance, using type as the first choice and revealing its available rows in place. |
| People with tight schedules can scan times immediately. Eligibility labels need room to stay readable. | People match a fault to a type first. Seeing all times takes an extra action. |

**Decision and synthesis.** Ask which uncertainty residents usually have first, date or repair eligibility. In an unattended draft, select A provisionally because the brief centers on availability. Save B as a wireframe. Borrow B's eligibility cue in the selected slot row so fewer invalid combinations proceed. Keep slot order as the dominant structure.

**Build and critique.** Start with “Book a repair bench”, then the session length and appointment list. At wide sizes align the slot list beside the “Bring your item and its power supply” instruction. On phones place that instruction after the available slots and repeat it on confirmation. Use plain time labels with tabular figures. Give the selected row a visible outline and selected state. Name the action “Review booking”, then show Saturday 11:30, Lamp and bench details with separate change links before “Confirm booking”. If the slot is taken, announce “11:30 just filled”, keep the entered details and bring focus to the available alternatives. On a narrow proof, make eligibility wrap beneath the time inside the same row instead of clipping it. Appointment capacity belongs in the focal area, so omit a promotional hero that competes for the first glance.

**Verify and hand off.** Serve the selected build and at both widths book the Saturday 11:30 Lamp slot with keyboard and pointer. Confirm that the summary matches, changes preserve the other fields, and a fixture-driven collision announces unavailability and offers another slot. Review focus, names, contrast, zoom, overflow and performance per [web verification](../verification.md). Hand off the tested route, availability fixture, directions, selected status and screenshot or test evidence. Without a browser, mark the visual and interaction checks pending and include those reproduction steps.

## Native GUI — field recording annotations

![Trail Log desktop mockup showing Bridge wind, a waveform and an annotation at 00:37.240](../assets/trail-log.png)

*Interface mockup with a synthetic waveform and a focused annotation editor. Native behavior requires a target build.*

**Brief and material.** Trail Log is a macOS utility for an editor annotating field recordings from a keyboard. Use two local test items, `Creek east.wav` (02:18) and `Bridge wind.wav` (00:54), and use their waveform or a labeled fixture when source audio is unavailable. The repeated task is saving “Bridge rattle” at 00:37.240 on `Bridge wind.wav`, checking the timestamp, and continuing through the recording. The waveform and selected time are the owned visual assets.

**References before style.** Apple documents platform keyboard conventions. Preserve system Undo and familiar menu actions. Krita documents a navigable overview attached to detail editing. Transfer the overview and detail relationship with a keyboard path to the same view. Nintendo documents preserving essential cues with restrained chrome, and Atlus describes responsiveness in expressive menus. Keep the playhead and timestamp visible through a change of mode. Let newly saved markers appear immediately and avoid borrowing any game's menu composition or artwork. For offline inspection of `detail-and-context`, `annotation-editing`, and `undo-focus-continuity`, use [`craft-annotation`](executable/craft-restraint/craft-annotation/DEMO.md). Its primary native shell and same-content [`anchored-live-editor`](executable/craft-restraint/craft-annotation/demo/anchored.py) alternative make draft retention, complete-context undo and focus continuity inspectable; its synthetic Xvfb evidence does not establish this example's target-platform or VoiceOver behavior. [Apple keyboards](https://developer.apple.com/design/human-interface-guidelines/keyboards/) · [Krita Overview](https://docs.krita.org/en/reference_manual/dockers/overview.html) · [Nintendo designer account](https://www.nintendo.co.jp/jobs/keyword/150.html) · [Atlus developer interview](https://www.famitsu.com/news/202311/29325647.html)

**Compare at the same fidelity.** Prototype the same recording list, waveform, timestamp, note, add/edit/undo states and window sizes. Sketch or run both at 960×640 and 700×500 points for this example.

| A · Persistent inspector | B · Focused annotation |
| --- | --- |
| Waveform stays beside a notes inspector with timestamp and edit field in view. Previous notes can be compared while typing. The inspector narrows the waveform. | Waveform takes the main pane. Add Annotation opens an editor beside the playhead with an editable timestamp. The waveform stays wide. The user must close the editor to return to full navigation. |

**Decision and synthesis.** Ask whether most sessions compare past notes or add successive notes while following a recording. Pick B provisionally for a keyboard-led recording pass and keep A as a state mock. Borrow A's always-visible current timestamp in the transport bar. It anchors the recording when the temporary editor is open without keeping the full inspector present.

**Build and critique.** Use a native sidebar and a single horizontal waveform with a full-recording overview. If the overview supports panning by dragging a visible-area rectangle, add keyboard-accessible pan and zoom controls. Label the playhead with elapsed time as well as an accent so it survives grayscale or alternate contrast. Add Annotation focuses the note field and shows the captured timestamp. Saving adds the marker immediately, returns focus to the timeline and exposes the action through the Edit menu's Undo. At the smaller window, an anchored editor might obscure the pin. Move the editor beneath the timeline there and retain its timestamp and focus behavior. Use a brief static or animated highlight only to locate the new marker. Where the temporary layer obscures busy waveform content, use a solid reading surface.

**Verify and hand off.** On macOS, open `Bridge wind.wav`, move to 00:37.240, add the note, edit it and undo the edit with the keyboard. Check that focus, the announced note and marker position match in both window sizes and with VoiceOver. Exercise appearance, increased contrast and reduced motion if the highlight animates. Record the OS, app build, fixture and evidence. A browser mock can support a hierarchy decision. Native shortcut, window and VoiceOver checks remain pending until run on the target.

## Static — community theatre season poster

![Harbor Theatre poster with three performances, aligned May dates and a narrow red curtain crop](../assets/theatre-poster.png)

*Screen proof of the schedule-led direction with a simulated curtain. Physical print checks are separate.*

**Brief and material.** Harbor Theatre needs an A3 portrait noticeboard poster that announces three performances. The approved fixture reads “Harbor Theatre · Autumn on Stage”, “The Lantern — 14 May”, “Low Tide — 21 May”, “Night Watch — 28 May”, “All shows 19:30 · Mill Hall”, and “Tickets at the Mill Hall box office”. The theatre supplies a photograph of its stage curtain with a distinctive stitched seam. At a glance, a passerby should identify the season and dates. At reading distance, they should find time, venue and ticket instructions.

**References before style.** Pentagram's published Public Theater case describes a constant identity with seasonal variation. Transfer stable placement for the venue and programme while allowing imagery to vary. The curtain seam in the supplied photograph can also suggest a structural divider rooted in this theatre. Interpret Albers's adjacency principle by proofing the schedule color against the curtain and paper rather than judging standalone swatches. Route `reading-measure`, `baseline-grid-construction`, or `long-copy-fitting` + `static` to [`swiss-measure`](executable/swiss-measure/DEMO.md) for a content-led measure check. Compare its schedule-led demo with the same-content [`reading-led-75`](executable/swiss-measure/demo/reading-led.svg) alternative, while keeping this poster's image-led comparison as a separate decision. SVG bounds are useful geometry evidence, not the theatre poster's PDF, physical-print or viewing-distance approval. [Public Theater case study](https://www.pentagram.com/work/25-years-at-the-public-a-love-story?setKey=4) · [Yale on Interaction of Color](https://whc.yale.edu/interaction-of-color-by-josef-albers)

**Compare at the same fidelity.** Use identical copy and the same photograph on two A3 thumbnails, then show both at reading size.

| A · Schedule-led | B · Image-led |
| --- | --- |
| The upper left carries the season title. Three stagger-free title/date rows dominate the middle and a narrow curtain crop sets the right edge. Venue and tickets share a baseline at the foot. | A large curtain crop fills the upper portion. The same headline is set against the image and the three rows occupy a quieter block underneath. Venue and tickets sit at the foot. |
| Date scanning is immediate. The narrow crop carries less atmosphere. | The image establishes theatre atmosphere at a distance. Dates have less area and image text needs a contrast proof. |

**Decision and synthesis.** Ask whether this site competes for a glance or already attracts readers who will pause. Choose A provisionally for a busy noticeboard. Borrow the close crop from B so the stitching remains recognizable in a narrower image field. Align the seam with the division between the schedule and the photo, so it supports the existing structure.

**Build and critique.** Make a repeatable title/date rule with flush-left titles and a stable right-hand date column. Keep the title and venue positions fixed for later seasons. Use a deep neutral on a light paper field for the schedule. Reserve the curtain's sampled red for a small divider or label after proofing. If a thumbnail loses the venue, give “Mill Hall” more weight within its information block and tighten adjacent spacing. Test the longest title before settling column widths. At full size confirm the dates align and that the schedule remains legible when adjacent to the red crop.

**Verify and hand off.** Open the exported PDF at thumbnail and 100%, compare every line to the fixture and confirm A3 trim (297×420 mm). Review crop, clipping, font handling and image resolution. Check print profile and bleed against the printer's spec, then proof at size and at noticeboard distance. Deliver the editable source and requested export with proof status. If there is no printer spec or physical proof, mark those checks pending and record the PDF's actual settings separately.

## Offline showcase — Plume

![Plume print with a silver betta weaving its scarlet tail between pearl letters on a deep blue ground](../examples/showcase/desktop.png)

Open the [working print](../examples/showcase/index.html) locally. Choose **Fins** or **Scales** to inspect the same illustration up close. Two letterforms cross in front of the fish so the title stays legible at full size. See the [phone render](../examples/showcase/phone.png) and [design decision and reproduction steps](../examples/showcase/PRODUCT.md).
