# Swiss availability — executable reference

## Route and evidence boundary

Use `swiss-availability` for **availability comparison** when repeated booking slots must be compared across time, eligibility, selected and unavailable states. The problem comes first, then the `web` medium. Do not choose this route for a promotional hero, Swiss surface styling, or a choice that is clearer as a simple noninteractive list.

The [machine-readable package](reference.json) carries all metadata. Evidence labels have precise meanings:

- **[O] observed** — the original core emitted the hashed state artifacts under `expected/`; scope is `runtime`/`export`, not visual observation.
- **[P] published** — W3C APG publishes grid keyboard and selected-state guidance. The pinned W3C transaction example and license remain research inputs, not reobserved code or bundled assets.
- **[I] inferred** — time-led alignment, redundant state text and collision continuity are the proposed HelixSkills transfer, not an upstream visual claim.
- **[U] unresolved** — actual visual quality, assistive-technology behavior, keyboard behavior in a real browser, and narrow-screen usability need separate runtime review.

No third-party screenshot, W3C transaction content, remote shell, custom font, analytics, CDN or service is included. The repair services and dates are original tiny fixture content. All code and expected JSON were authored/generated for this package; no new open-source license is asserted.

## Open the two original structural alternatives

From this package directory, open [the primary time-led entrypoint](demo/index.html) in a browser without a build or server. It compares equal times across days in an ARIA grid with directional movement. Every unavailable state has text; a collision preserves the valid selection.

Open [the day-led alternative](demo/day-grouped.html) for the structural comparison. It replaces the grid with date-led semantic sections and chronological button lists. This is **not a color swap**. Both pages load the same generated `fixture-data.js`, which `verify` decodes and compares with the canonical [fixture](demo/fixture.json).

The transfer question is: **is the visitor comparing equal times across days, or reviewing one day chronologically before the next?** Retain the time-led grid only for the former. Use the simpler day-led structure for the latter instead of forcing grid interaction.

## Deterministic core and packaged verify

The browser-free core prints normalized state JSON:

```sh
python3 demo/core.py --fixture demo/fixture.json --layout row
python3 demo/core.py --fixture demo/fixture.json --layout day --output /tmp/swiss-day.json
```

Run the packaged check from any working directory:

```sh
python3 /path/to/swiss-availability/verify
```

It regenerates each layout **twice**, writes only to a temporary directory (or an explicit `--output-root`), compares SHA-256 bytes without overwriting `expected/`, and asserts:

1. selecting booked `mon-1000-gear` reports a collision while keeping `mon-0900-brake` selected;
2. the status explains the conflict, continuing selection and availability in text;
3. the primary has three time-led groups and the alternative two date-led groups;
4. both structures retain all six semantic states and the same fixture hash;
5. generated browser fixture content equals `demo/fixture.json`.

Expected deterministic artifacts:

| Artifact | SHA-256 | Evidence limit |
| --- | --- | --- |
| [Time-led state](expected/primary.json) | `d3f471ee1e6616e1bca9a5592d82972c55cf9c6eef8967d4713fbf48b8852ded` | Selection, collision, grouping and textual state; not a render. |
| [Day-led state](expected/alternative.json) | `5a794565cd2c0b7b73093aaa33feeee7d092dcaf691c6abb6b011d7547e1495a` | Structural ordering over identical content; not a usability result. |

The reference-level command is:

```sh
python3 skills/helix-design/scripts/validate_references.py \
  --root skills/helix-design/references/executable \
  --report /tmp/swiss-reference-report.json
```

An isolated run requires an actual pre-isolation namespace descriptor in addition to `unshare`:

```sh
sh -c 'exec 3</proc/self/ns/net; exec unshare -Urn -- \
  python3 skills/helix-design/scripts/validate_references.py \
  --root skills/helix-design/references/executable \
  --network-sentinel --network-reference-fd 3 \
  --report /tmp/swiss-reference-offline.json'
```

The validator uses `stat`/`fstat` and `readlink` on the current namespace and inherited external namespace descriptor. The namespace must differ; a missing descriptor, same namespace, fake declaration, or unreadable handle fails closed. The declared negative sentinel makes a direct numeric-IP HTTP request without DNS or proxies and returns a versioned JSON outcome. Only an `OSError` with an allowed network-denial `errno`, the required protocol exit status, and verified namespace identity can pass. Retrieved HTTP, success, timeout, DNS targets, invalid JSON, traceback prose (including `urlerror`) and unrelated errors fail. `--isolation-mechanism` and `--isolation-command` are retained only as non-evidentiary annotations, never as proof.

Read [the local execution record](offline-run.json) for the exact execution route, namespace identities, core states, hashes and structured sentinel result. A proxy variable, prompt instruction, declared command, Python socket guard, or successful ordinary run is not OS-level offline proof.

Optional Chromium capture is probed and reported separately. A successful capture command is not an inspected visual-quality claim; an unavailable browser is not a failed deterministic core and is never converted into a render pass.

`RealChromiumNavigationTests` uses matching ChromeDriver/Chromium when both binaries exist and otherwise reports an explicit real-browser skip. It drives the actual no-build HTML over `file://` (the local WebDriver control connection is not an application service) and checks four coordinate-based grid directions, Enter selection, occupied-slot focus/collision in both views, and the 390 px scroll affordance. It also scrolls to and measures the second day instead of treating JSON or process exit zero as browser evidence.

## What transfers — and what does not

Transfer:

- align equal comparison units when that matches the task;
- use tabular figures and stable state labels to support scanning;
- expose selection and availability redundantly in text/semantics;
- preserve prior valid intent and explain a collision;
- compare a genuinely different information structure using identical content.

Do not copy:

- W3C transactions, DOM, styles, branding, license text or screenshots;
- Swiss red, Helvetica, poster grids, or other trade dress as a substitute for an interaction decision;
- an ARIA grid where a simpler list suffices;
- silent selection loss, color-only availability, or a structural “alternative” that changes only decoration.

## Reference-transfer trace and critique route

[The original inspection trace](reference-transfer.trace.json) joins the verbatim brief hash, package input fingerprint, opened evidence, observations, decisions, identical-fixture alternative and render status. The fingerprint method is deterministic over package inputs sorted by relative POSIX path, with byte length and file SHA-256; downstream `*.trace.json` and `offline-run.json` records are excluded because they are created after the inspected input package. This is a local T300 inspection trace, **not** a scored T350 generation, independent QA, or blind comparison result.

Critique real output separately at 1440×900 and 390×844 after capturing both variants and a collision state. Check whether the same-time/day grouping supports the intended scan, whether focus and selection remain visible without hue, whether status text survives reflow, and whether horizontal overflow damages the task. Record actual captures and defects before calling a render critique `inspected`. Until then, deterministic JSON is evidence of model behavior only.

The corpus-wide `INDEX.md` is deliberately absent here; only an explicit later T340 invocation may generate it.
