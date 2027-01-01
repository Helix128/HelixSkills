# Craft annotation — native executable reference

## Route and evidence boundary

Use this for repeated annotation/detail work where navigating or switching an editor must not lose the selected recording event, exact timestamp, uncommitted copy, command history or actual keyboard focus. Do not use it when a short modal edit provides an adequate flow without repeated comparison of surrounding details. The [machine-readable reference](reference.json) and [causal transfer trace](reference-transfer.trace.json) are the metadata sources of truth.

- **[O] observed** — deterministic model/SVG/negative paths, mandatory real-Tk source structure, 21 main-flow steps plus six focused Entry/Text cases with 33 actual event records, and two directly inspected `1560×1100` own-window captures.
- **[P] published** — [Krita 5.3 Overview](https://docs.krita.org/en/reference_manual/dockers/overview.html) documents full-image navigation/zoom/view-rectangle behavior; the inherited [Apple Keyboard HIG](https://developer.apple.com/design/human-interface-guidelines/keyboards/) supplies keyboard-convention guidance. Neither was rerun or copied as a complete application.
- **[I] inferred** — retaining exact context, separating drafts/saved state and snapshotting the whole editing context are this package's transfer hypothesis, not a source-prescribed interface or proven user-performance improvement.
- **[U] unresolved** — VoiceOver/screen readers, other platforms/themes/scaling, broader physical input, general resize behavior and user preference between arrangements.

The recording event names, annotation text and 256 integer waveform values are new synthetic fixture content. Arbitrary amplitude units are not audio, sound pressure, voltage, sensor data or calibrated physical measurement. No real recording or third-party widget code, imagery, icon or sound is bundled.

## Open the actual native editor

From this package directory:

```sh
python3 demo/native.py                 # persistent inspector
python3 demo/anchored.py              # same shell, initially anchored editor
python3 demo/native.py --probe-tools  # availability only, not a UI pass
```

`demo/native.py` creates real `tk.Canvas`, `ttk.Treeview`, `ttk.Entry`, `tk.Text` and `ttk.Button` objects linked to `core.AnnotationSession`. The anchored wrapper starts that same implementation rather than a generated mock. `[dependencies.lock.json](demo/dependencies.lock.json)` exactly records tested host Python **3.14.10** and Tcl/Tk **8.6.16**. Xvfb and ImageMagick are optional observation tools, not model dependencies.

### Actual keyboard command path

No drag is required. Every displayed command below is bound to the shared model or real widget action.

| Input | Actual action |
| --- | --- |
| PageUp/PageDown or Alt+P/Alt+N | Previous/next marker; unsaved drafts stay per marker. |
| Home/End on overview or marker list | First/last marker. |
| Alt+Left/Alt+Right | Pan −1500/+1500 ms without changing selected marker/timestamp. |
| Alt+Up/Alt+Down | Zoom out/in without changing selected marker/timestamp. |
| F6 | Move to the next target from actual `focus_get`/`FocusIn` state. |
| Type in label/note | Update only the selected marker draft; an empty intermediate draft is allowed. |
| Ctrl+S or Ctrl+Return inside editor | Explicitly save the current draft; reject an empty save without dropping it. |
| Ctrl+Z | Restore one complete previous saved/draft/marker/viewport/layout/focus snapshot. |
| Ctrl+Y or Ctrl+Shift+Z | Reapply the next complete snapshot. |
| Ctrl+L | Move the same editor between persistent and anchored arrangements without clearing history. |
| Return on Save/Undo/Redo/Layout button | Activate the focused native button. |
| Tab | Native independent focus movement; `FocusIn` synchronizes the model. |

The Text widget's private `undo=False` is intentional: **Ctrl+Z/Ctrl+Y operate the shared command stack**, so undo is not just text reversal. An initial latch draft survives selecting relay and returning. Relay is explicitly saved; undoing selection, save and draft restores the prior marker, saved source, editor content, viewport and focus. Three redos reapply those exact named commands.

Each native command frame optionally stores JSON-native actual widget identity (`annotation-label` Entry versus `annotation-editor` Text), Entry INSERT/selection/xview and Text INSERT/`tag SEL`. `KeyPress` captures state before Tk class bindings mutate content. Regrid/content updates finish before caret/ranges/focus are restored; X11 callbacks are drained under a mutation guard before final hashed after-frames are captured. Focus callbacks cannot create duplicate commands. Headless legacy JSON omits this optional context.

After reviewer P2, the long Entry layout regression additionally reads actual `Entry.bbox`: undo exposes the complete final glyph at index 91 with meaningful tail context, redo preserves it at the new widget width, and caret 45 remains visible without jumping to End. This host has no usable `Entry.see`; the implementation waits for Configure inside the restoration guard and uses supported `xview` only at the actual text-end, otherwise current-index xview. It never rewrites the model/text or forces a middle caret to end. Fractional scroll positions are host measurements, not assertions.

The focused real-X11 checks assert Entry caret `4→5` on the original text, undo to Entry caret `4` (not Text), redo from actual Text back to Entry caret `5`, and Save→undo→redo returning each real target. Entry range `2..6` is restored verbatim and no replacement selection is invented. Text goes `1.5→1.6`, undo to `1.5`, redo to `1.6`, then inserts at `1.7` instead of appending. `tag SEL 1.0–1.49` returns on undo and is empty after true replacement redo. Long Entry typing reaches `91`; markers keep their own values/carets; Home/End are `0/91`. Ctrl+L from Entry keeps Entry, range and caret through both layouts. These checks read `focus_get`, widget indices and tag ranges after real events, not just core state.

## Real native interaction/capture observation

Regenerate the optional real-X11 proof when the probe finds the tools:

```sh
OUT=$(mktemp -d)
xvfb-run -d -s '-screen 0 1600x1200x24' \
  python3 -B demo/native.py --smoke --output-root "$OUT"
```

The smoke creates a real Tk window, generates actual key events, edits real Entry/Text widgets, compares model and `focus_get`, requires all six marker row boxes and mapped parent-bounded controls, checks final text characters, then captures the top-level native window by ID. It fails if any required control/row is clipped; no fake widgets, fake display or GPU claim is used. Missing tools exit as `unavailable` through the probe and are never a pass.

| Inspected original capture | Direct observation |
| --- | --- |
| [persistent native window](expected/native-persistent.png) | All six markers, exact latch/timestamp, saved source, dirty draft, save control, undo/redo state and full keyboard help at `1560×1100`. |
| [anchored native window](expected/native-anchored.png) | Same session state after Ctrl+L, all six table rows, complete inspector/editor/save/status/help at `1560×1100`; editor focus retained. |

The [21-step main-flow plus six-case/33-record runtime report](expected/native-smoke.json) and [direct capture review](expected/capture-review.json) contain actual hashes, exact focus/caret/selection evidence, geometry and limitations. Earlier clipped captures and the P1 focus/caret defects were rejected; the final PNGs are byte-identical originals, while the enriched runtime JSON and source/evidence hashes changed. This is worker inspection, not independent QA or an assistive-technology result.

## Mandatory headless core — additional evidence, not shell replacement

Open exact reproduction instructions in the [core model](demo/core.py), or run relative commands on an installed copy:

```sh
OUT=$(mktemp -d)
python3 -B demo/core.py --fixture demo/fixture.json \
  --variant persistent-inspector --format json --output "$OUT/persistent.json"
python3 -B demo/core.py --fixture demo/fixture.json \
  --variant anchored-editor --format svg --normalized --output "$OUT/anchored.xml"
python3 -B verify --output-root "$OUT/verify"
```

`verify` performs **two** independent runs and compares normalized JSON, raw SVG SHA-256, canonical XML, whole-state semantics and native source/lock structure against [expected](expected/negative-paths.json). It does not write package inputs. Seventeen negative paths per run reject missing selection/focus, invalid zoom, empty explicit saves, non-serializable or wrong-marker native contexts, incorrect native frame hashes/caret/selection restoration, stale expected semantic/operation hashes, timestamp/focus/foreign-object mutations, duplicate markers, malformed JSON and unknown arrangements.

Primary headless artifacts:

- [persistent JSON trace](expected/persistent-inspector.json) and [anchored JSON trace](expected/anchored-editor.json), including full operation before/after hashes;
- [persistent state SVG](expected/persistent-inspector.state.svg) and [anchored state SVG](expected/anchored-editor.state.svg), explicitly marked `headless-not-native-capture`;
- normalized XML equivalents and [shell structure](expected/shell-structure.json), which proves source/AST adapter/main-flow/lock linkage only.

The global executable validator independently rejects `native_shell_missing`, native JSON/SVG entrypoints, missing locks, adapter/core/main-flow linkage failures and nonexact dependency versions. Unavailable optional native execution cannot erase those structural requirements.

## Comparison and transfer

The [persistent](expected/persistent-inspector.normalized.xml) and [anchored](expected/anchored-editor.normalized.xml) alternatives share one canonical [synthetic fixture](demo/fixture.json), semantic hash, selected `m-latch`, immutable `6750 ms`/`00:06.750`, viewport, focus, saved/draft content and command history. Only the real workspace arrangement changes. The [alternative native entrypoint](demo/anchored.py) is the same running mechanism, not a screenshot crop.

Transfer exact context preservation, per-marker draft/save separation, complete undo/redo snapshots and an actual keyboard path. Do not copy Krita's full application, Apple/macOS-only conventions, real recordings, source assets or broad usability conclusions. Optional native evidence is explicitly limited to this host/window. No corpus-completeness claim is made; `INDEX.md` remains reserved for T340.
