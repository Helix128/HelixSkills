# Editorial reading — executable reference

## Route and evidence boundary

Use `editorial-reading` for substantive long-form reading with chapter navigation, actual footnotes, provenance disclosure and deliberate pacing. Do not use it for operational dashboards, content-free serif styling, scientific authority or an assistive-technology/cross-browser certification. Bellwater, its people and all measurements are fictional originals; the chart is synthetic teaching data.

The [machine-readable reference](reference.json) is the metadata source of truth.

- **[O] observed** — two-run HTML/JSON generation and mutation checks; Chromium DOM/focus observations; direct review of the 15 listed local demo PNGs.
- **[P] published** — the T200-cited [Jen Simmons interview transcript](https://www.zeldman.com/2018/05/02/transcript-intrinsic-web-design-with-jen-simmons-the-big-web-show/) publishes grid/white-space commentary. T302 did not newly observe upstream artwork and imported no transcript text or assets.
- **[I] inferred** — semantic-first long-form pacing with reversible note focus is a proposed transfer, not a universal reading-performance result.
- **[U] unresolved** — screen readers, Firefox/Safari, physical devices, 200% and text-only zoom, human comprehension and OS-level network isolation were not established here.

Source reuse is `reference-only`; demo/captures are `original`. No separate open-source license is invented. No copied editorial artwork, third-party prose beyond citations, custom font, remote asset or footage is bundled.

## Open and compare

Open the [paced-spread primary](demo/index.html) and [linear-flow alternative](demo/linear.html) directly. Both use [the identical canonical fixture](demo/fixture.json) with SHA-256 `222f92787dea14174f1dd0f4f512cd7fb569e8303d3997d20e9a97179c740c14`.

| Decision | Paced primary | Linear alternative |
| --- | --- | --- |
| Chapter index | Sticky rail at desktop | Static stacked index |
| Useful interval | Quote plus original synthetic chart | Identical quote/chart in regular flow |
| Instrument chapter | Dense two columns at desktop | One regular flow |
| Closing chapter | Calm offset passage | Regular linear passage |
| Semantic content | 27 source IDs in canonical order; four chapters, three notes, nine observations | Exactly the same IDs, roles, strings, observations, targets and order |

The comparison question is **whether varied dense/calm spreads help this field notebook or a regular linear flow is clearer**. Neither is declared a usability winner. At 48rem and below, both collapse to the canonical single flow. The difference is structural, not a color swap.

## Reading and keyboard route

The DOM order is publication → title/deck/byline/disclosure → chapter index → article chapters/figure → notes. Each note reference has a unique `note-ref-*` ID and targets a `role=doc-endnote` item. Non-control targets have `tabindex=-1`; local activation sets hash and focus. Every note has a specific **Return to text** link to its originating reference.

Observed Chromium 159.0.8154.112 keyboard route:

1. First Tab reaches `skip-link`; Enter focuses `main-content`.
2. Tab reaches `index-first-light`; Enter focuses `chapter-first-light`.
3. The next Tab reaches `note-ref-station-note-opening-paragraph`.
4. At 390px, Enter focuses and highlights `note-station-note`; Tab reaches Return; Enter restores the originating reference.
5. Enter on the chart `<summary>` opens the nine-row observation table. Null cells remain “not observed.”

This is key-dispatch/browser evidence, **not** a screen-reader announcement or complete manual keyboard audit.

## Deterministic core

From this package directory:

```sh
python3 demo/core.py --fixture demo/fixture.json --variant paced --output /tmp/editorial-reading.html
python3 demo/core.py --fixture demo/fixture.json --variant linear --output /tmp/editorial-linear.html
python3 demo/core.py --fixture demo/fixture.json --variant paced --report --output /tmp/editorial-primary.json
python3 -B /path/to/editorial-reading/verify --output-root /tmp/editorial-reading-output
```

The required verification runs from any working directory, including a copied installed skill. It emits each HTML/JSON pair twice in scratch space, compares both normalized expected JSON artifacts and committed demo bytes, parses actual source HTML, rejects eight mutation classes per run, computes color contrast, and never writes into `expected/`.

| Deterministic artifact | SHA-256 | Boundary |
| --- | --- | --- |
| [Paced semantic state](expected/primary.json) | `b0cbe8f3e81570a3f3b4a849f0f988b5b1da336cfb0abdf7199d5cb54a1aa345` | 27 source records and interaction contract; not pixels. |
| [Linear semantic state](expected/alternative.json) | `c7c379a34222ea22885bbed8769f09410c88368f36ee34898a21560fca5e37b3` | Same fixture/source order, genuinely different composition. |

The shared validator can additionally run `browser-desktop-smoke` and `browser-mobile-smoke` when `/usr/bin/chromium` is available. Optional unavailability is not a pass. Required core success is not browser evidence.

## Exact browser/render evidence

`expected/browser-automation.json` records Chromium version, five viewport DOM inventories, keyboard states, no page network URLs, and direct River `view_image` review of every PNG below. Captures use device scale factor 1. Full-page screenshots are supplemented by actual body/chart/dense/focus crops. `expected/browser-runtime.txt` records the runtime.

| Directly inspected capture | SHA-256 | Direct observation |
| --- | --- | --- |
| [desktop-chapter-focus.png](expected/desktop-chapter-focus.png) | `c0a442870b8666d8de302f1154b870dfd34565f41ca68455e3c27c487420904b` | Desktop keyboard read: after chapter activation the next Tab visibly focuses the inline [1] note reference. |
| [desktop-chart-crop.png](expected/desktop-chart-crop.png) | `0575b4fc0e72d5c6188d12c0ab34fcbd6351b6a402b4412d206e2cf25b16c441` | Direct chart crop: synthetic series, explicit 06:11 gap, caption role contrast and summary disclosure are legible. |
| [desktop-dense-crop.png](expected/desktop-dense-crop.png) | `b67cf8a3bf79d464735fd99177d7fa928911259a851fe006b0062ed18c6b340a` | Direct dense-chapter crop: two balanced reading columns, inline note target and unchanged prose order; no overlap. |
| [desktop-linear-full.png](expected/desktop-linear-full.png) | `88104593ce483002627bb57c5d8c6622328493e391ffdc9246f26aea205909fb` | Full desktop linear read: all 27 source-content IDs remain visible in the same canonical order. |
| [desktop-linear.png](expected/desktop-linear.png) | `8addabb572def35478645a71276bd8eefe79ab74210642d903b3debc40dd42ce` | 1440x1000 same-content linear alternative: centered single-flow composition and static chapter index. |
| [desktop-primary-full.png](expected/desktop-primary-full.png) | `00f258d46f62e1ad900411cef1718bb7d49010e980852beddaec60843e534dd8` | Full 1440px read: chart, dense two-column chapter, calm indented closing chapter and endnotes form distinct pacing regions. |
| [desktop-primary.png](expected/desktop-primary.png) | `0eac2448f173ef2baa962d17f5fee2ffb9bcb3bc633385eacd095b7188bcc58d` | 1440x1000 first read: wide title, deck/byline, chapter rail and start of long-form body; no visual overflow. |
| [mobile-chart-details-focus.png](expected/mobile-chart-details-focus.png) | `85441f97fa32fedd4275d7015efcd759cd46cd8155b6601419e828cc6a8ebba6` | 390px keyboard-open details: blue summary outline, accessible nine-row table and not-observed cells are visible. |
| [mobile-footnote-focus.png](expected/mobile-footnote-focus.png) | `91c9d73d6ce7c64ff883ccb3938955c9ed685ca4c4296843b35614fe4658c5d8` | 390px keyboard note state: yellow target highlight and blue focus outline surround the complete first endnote; return link is visible. |
| [mobile-linear.png](expected/mobile-linear.png) | `da4f0bf81a6bdaf34f9f7cf2bc24aae9a95d7ba7f12f3f601430b703dfbf42e4` | 390x844 linear alternative: regular spacing and one-column reading without content loss. |
| [mobile-primary-full.png](expected/mobile-primary-full.png) | `f1a6b4ec580eb7cf9801bfefcb9a84b0d0540855491ede22fd9de3ade5b8a6aa` | Full 390px read: all chapters, quotations, chart, notes and return links remain present in one column. |
| [mobile-primary.png](expected/mobile-primary.png) | `ad124c9bc93da421a0ed50aa0f5616caef422bf40822fd49b72e58442bc27227` | 390x844 first read: title/deck/disclosure/index remain in semantic order with no horizontal crop. |
| [mobile-reading-crop.png](expected/mobile-reading-crop.png) | `cb84a39a296631d3fb28418fcb57ceffb2b61d283c86c9639da0519ada833397` | Direct 390px body crop: comfortable running measure, inline [1] note link, paragraph/chapter transitions and no clipping. |
| [mobile-return-focus.png](expected/mobile-return-focus.png) | `6c504b3d354db1c3295ffd279ebb7cd7c283709c0ede61a11ffc4e7acf6fe638` | 390px return journey: source note reference has focus again and subsequent prose remains in place. |
| [narrow-primary.png](expected/narrow-primary.png) | `721cd3697843e01885564b920fb1472c76f69bd0a06310887b72a410a8731b20` | 320x800 first read: publication/title/navigation wrap rather than forcing horizontal scrolling. |

### Inspection and repair

Direct review found and corrected a phantom chapter number on the alternative link, missing target highlighting when hash updates used `pushState`, and a non-opening keyboard details control. Final images show no phantom marker, a highlighted/focused note and an opened table. No independent QA or human reading study is implied.

## Transfer and exclusions

Transfer:

- establish canonical semantic order before surface composition;
- preserve note/chapter targets and reverse focus journeys;
- change actual columns/index behavior/pacing in same-source alternatives;
- test narrow reading and chart/table crops, not only first-view screenshots;
- state fictional/synthetic provenance beside the content it qualifies.

Do not copy source text/assets/artwork/trade dress; do not apply an editorial skin without real copy; do not reorder semantics decoratively, retain desktop columns on mobile, create a color-only alternative, infer scientific validity, or equate Chromium evidence with assistive-technology, independent-QA or corpus-complete approval.

## Remaining unavailable checks

- Screen readers, Firefox/Safari and physical devices.
- 200% zoom, text-only zoom and human comprehension/performance.
- OS-level network isolation. The observed page made no network URL requests and the core uses package-local assets, but that is not namespace proof.

The [transfer trace](reference-transfer.trace.json) joins evidence → observations → decisions → the same-fixture alternative → inspected critiques. Two Editorial packages do not complete the shared 12-reference corpus. `INDEX.md` is intentionally absent and reserved for T340.
