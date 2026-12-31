## Stack
Markdown Agent Skills package and sourced research artifacts. Reuse the running client's built-in tools and existing project verification. Keep client installation details out of the shared workflow.

## Directory Structure
- .hypercoop/artifacts/T00X.md: one per research task.
- docs/: contracts.

## Data Model
Each artifact: one section per item (brand, designer, skill), with URL, signature traits, transferable principle.

## API/CLI Contracts
Artifacts follow researcher.md sections (Sourced facts, Unverified, Inference, Gaps, Confidence, Recommendation); source URLs inline; ends with a 10-line summary.

## Build Phase Layout
skills/helix-design/
- SKILL.md: protocol, short, links to the rest
- axes.md: seeded axes, blend rule, exclusion list
- atlas/<base>.md: six base files
- fundamentals/{type,grid,color,motion,imagery}.md
- floor.md, slop-check.md
- collaboration.md: developer interview and interactive A/B checkpoints
- verification.md: repeatable browser and project checks for the selected build
- evals/briefs.md, evals/rubric.md
Axis names are fixed: base, material, culture, type, color-logic, layout, motion.

## Cross-agent release

- `skills/helix-design/` remains the source of truth. A separate installation guide documents the full-folder copy into the client's discovery directory. Use standard frontmatter and portable relative links in the package.
- The shared workflow handles brief, reference gathering, comparison, decisions, synthesis and critique. The axes and atlas support exploration as the brief permits. Existing web craft and browser checks remain the web implementation path.
- On-demand guides cover native GUI and static work. Web checks cover the browser and primary flow, native GUI checks cover platform behavior and assistive input, and static checks cover composition at intended size and export integrity.
- Reference notes record the URL or supplied asset, evidence type, observed property, proposed transfer and what to discard. Decision notes capture the open question, comparable alternatives, selection and any provisional status.
- Client adaptation uses available search, inspection, rendering, question and verification capabilities. When a capability is absent, preserve the design decision where possible and record skipped evidence explicitly. No client-specific tool call is required by the core.
- [Portable authoring and design workflow](../.hypercoop/artifacts/T009.md) and [cross-medium design references](../.hypercoop/artifacts/T010.md) ground the release. Static validation and manually operated client smoke checks provide compatibility evidence.

## Installer and CI

- `install.sh` discovers directories with a `SKILL.md` beneath `skills/`. The user-level destinations are `~/.agents/skills/` for Codex and Gemini CLI and `~/.claude/skills/` for Claude Code. Installation uses local copies and stages updates beside their destination so an incomplete copy can be rolled back.
- `tests/test_install.py` validates the package and drives the menu in an isolated temporary install root. `.github/workflows/validate.yml` runs the same checks on Linux and macOS with read-only repository access.

## HelixLuma

- `skills/helix-luma/SKILL.md` routes to editing, procedural rendering or Photoshop references on demand. HelixDesign can supply visual direction when available. HelixLuma executes and verifies the image work independently.
- Local edit recipes keep the source, vector mask, operations and export separate. The procedural example shares a field and palette across a Python standard-library PNG renderer and a self-contained WebGL2 page. Photoshop UXP is an optional desktop route for retaining paths and layers.
- The shared installer discovers the package. Existing CI runs the package and CPU example tests. Renderer and Photoshop verification use the actual target where available.
- Both skills ship independent on-demand tool guides. Their instructions probe capabilities at runtime. `docs/VISUAL-TOOLS.md` documents generic CPU and GPU routing without recording individual hardware or software inventories.
- Suite installation and individual installation use the same local copy logic. GitHub-facing docs use relative links and static image files, with the contributor workflow in its own guide.

### Local recipe engine

- Python CLI in `skills/helix-luma/scripts/`. Pillow and NumPy are installed in the operator's Python environment. Pillow's LittleCMS support performs ICC conversion. GPU support is optional and detected by executing a probe.
- Version 1 JSON declares `size` in pixels and `layers` in bottom-to-top order. Layers reference original files relative to the recipe or describe editable text and shapes. Crop and adjustments are layer-local after EXIF orientation. Transformations and layer placement follow adjustments. Additive style layers derive from source alpha.
- Straight sRGB RGBA is the PNG boundary. Blend, resampling and mask interpolation use linear premultiplied values. Operations declare their working domain and edge handling. The project directory retains source paths and fonts. Derived files are created separately and are never overwritten.
- `luma.py inspect INPUT`, `luma.py render RECIPE OUTPUT [--preview MAX_EDGE] [--backend auto|cpu|gpu]`, and catalog lookup identify input properties, render output with backend evidence, and return effect recipes or dependency details. PNG is the reproducible output and preview is a resize of the same pipeline.
- A packaged effect inventory preserves source names and component provenance. Optional editor-specific routes remain explicit and are verified only against the actual target editor and requested feature.
- The compositor passes straight linear float32 RGBA and the validated operation record to effects, and uses premultiplied RGBA for filtering and blending. The baseline exposure operation stays in the compositor so backend validation and the effect library can advance independently. Optional modules provide catalog lookup and backend selection through the same CLI.
- The coverage inventory includes the Photoshop index and Gallery union, named effects from additional Photoshop surfaces, and GIMP entries by menu route. Named controls belong with their parent effect. The inventory retains GIMP submenu entries as navigation and aliases for listings that refer to the same effect.
- The showcase uses authored artwork and source files under each skill folder. Let the HelixDesign demo render offline. Keep the HelixLuma examples versioned and re-renderable through the installed CLI, with no required visual service.

### Previous Game UI demo site (`site/`)

Historical layout, superseded by AMOLED showcase update below.

- `site/scripts/build_site.py`: builds a deployable static bundle into a target output directory (`--out DIR`, optional `--assets-only` / `--strict`). Runs `skills/helix-luma/examples/local/run_marea.py` into a temporary staging folder, copies `site/recipes/marea-masks-viz.json` into that staging folder, renders both `site/recipes/` JSON files through `skills/helix-luma/scripts/luma.py`, and converts display plates exclusively into `<out>/assets/` (never committed under `site/assets/`) with canonical names: `plume-desktop.webp`, `plume-phone.webp`, `plume-detail.webp`, `marea-source.webp`, `marea-edited.webp`, `marea-masks.webp`, `marea-gain.webp`, `marea-poster.webp`, and `interference.webp` (from `skills/helix-luma/assets/interference.png`). Copies `skills/helix-luma/examples/local/marea-{edit,poster,gain}.json` and `site/recipes/*.json` into `<out>/recipes/`, copies `site/index.html`, `site/styles.css`, `site/app.js`, and `site/marea/*` when present (required under `--strict`), copies `skills/helix-design/examples/showcase/*` verbatim into `<out>/plume/`, copies `skills/helix-luma/examples/interference.html` verbatim into `<out>/interference/index.html`, and writes `<out>/.nojekyll`.
- `site/recipes/`: version-1 HelixLuma JSON recipes using relative inputs only: `plume-detail.json` references `../../skills/helix-design/examples/showcase/desktop.png`, while `marea-masks-viz.json` references sibling filenames (`marea-source.png`, `marea-sky-mask.png`, `marea-water-mask.png`) resolved after `build_site.py` stages it beside `run_marea.py`'s outputs.
- `site/index.html`, `site/styles.css`, `site/app.js`: vanilla HTML/CSS/JS Kinetic Stage Select hub loading `./assets/*.webp`. Defines semantic theme tokens on `[data-theme="plume"|"marea"|"interference"]` in OKLCH with sRGB hex fallbacks (`--ground`, `--surface`, `--surface-2`, `--ink`, `--ink-muted`, `--accent`, `--accent-ink`, `--accent-2`, `--rule`). Motion uses `transform`/`opacity` only, `linear()` spring easing with cubic-bezier fallback, optional `document.startViewTransition` guard, and `prefers-reduced-motion: reduce` instant state transitions. Zero audio.
- `site/marea/index.html`, `site/marea/marea.css`, `site/marea/marea.js`: standalone Marea Game UI studio with page-local CSS/JS (no dependency on `../styles.css` or `../app.js`) mirroring the hub's Game UI visual grammar and Marea OKLCH/sRGB theme tokens, loading `../assets/marea-*.webp` and `../recipes/*.json` and exposing 3 comparison modes (`grade`, `masks`, `gain`), layer anatomy, and inspectable JSON recipes.
- `tests/test_site.py`: unittest suite validating `build_site.py --strict`, asset and recipe integrity, WCAG 2.x AA contrast across all three themes, and Playwright + Chromium E2E checks across all 4 routes at `1440×900` and `390×844` plus reduced motion.

### Game UI reference pack (`skills/helix-design/references/game-ui/`)

- Research artifacts (`.hypercoop/artifacts/T012.md`–`T023.md`): one file per disjoint research slice across 14 game UI aesthetics (`T022` and `T023` cover two aesthetics each), using `search_web` and accessible primary sources (`interfaceingame.com`, GDC, developer interviews, academic/UI breakdowns). Blocked anti-bot sites (e.g., `gameuidatabase.com` Cloudflare challenge) are logged as unverified gates and never bypassed. No copyrighted screenshots are stored.
- Master synthesis (`.hypercoop/artifacts/T024.md`): deduplicated Top 100 global ranking (4-axis rubric: legibility, aesthetic cohesion, immersion/diegesis, responsiveness/motion), cross-aesthetic index matrix, and count verification.
- Skill pack (`skills/helix-design/references/game-ui/`): progressive on-demand directory (`INDEX.md`, `top-100.md`, and focused aesthetic/mechanism guides) linked via one concise row/line in `skills/helix-design/references/native-gui.md`. Keeps `SKILL.md`, `axes.md`, `atlas/`, and `site/` untouched.

### AMOLED showcase update

- `site/` remains vanilla HTML, CSS and JavaScript. The hub uses `styles.css` for shared colors and type and swaps only its preview, without document transitions.
- `site/marea/` keeps the existing URL for Last Train. Its layered frames come from cumulative HelixLuma operations on a bundled original station still, with staged masks and provenance. The site build runs `site/motion/render.py OUTDIR` to emit sequential lossless `photo-N.webp` frames from `0` and paired `mask-N.webp` images for the changes, `steps.json` with dimensions, source attribution and ordered step names, descriptions and regions, and the reproducible `motion-study.zip`. The browser loads precomputed pixels from `/motion/` relative to its Pages mount.
- `site/tidal/` renders an original fictional coast and vector field in Canvas 2D. A generated static preview ships with the bundle. Plume and Interference remain verbatim copies of the original skill examples.

- The verified static bundle can update the existing `gh-pages` branch without changing the hosting configuration. Relative URLs keep the repository-mounted Pages site working.

### HelixLuma region selection

- `luma.py mask spec.json output.png` accepts `size` and a `mask` from the recipe mask vocabulary. Connected-color selection runs with Pillow and NumPy. GrabCut imports OpenCV only when the selected mask calls for it. Selection and geometric/raster composition share the same coverage function as edit operations.
- Last Train uses a connected selection during the build and a reviewed, materialized GrabCut mask with its editable selection spec. OpenCV is optional for regeneration. The focus mask combines reviewed relative depth from Depth Anything V2 Small with GrabCut and a protected silhouette. The map is baked into the build and exposed by the focus inspection control. The distributed archive includes exactly the input files needed to render the photo recipes with the base dependencies.

## Production real-use upgrade

### Area tree

- `design/reference-core`: schema, validator, discovery and the first usable executable reference.
- `design/reference-packs`: eleven further executable references across the six atlas bases and three media.
- `design/evaluation`: reproducible pilot and full blind-comparison evidence.
- `design/game-ui`: the existing T012–T024/T129 lane, after the reference core and outside the release-critical path.
- `luma/flagship-core`: local dispatch, shared numerical/fixture helpers and optical effects.
- `luma/flagship-effects`: seven independent effect-family modules with their own fixtures and tests.
- `luma/verification`: contact sheets, visual evidence and installed workflow verification.
- `release/integration`: terminology, compatibility, clean installation, corrections and the final quality gate.

### Executable reference package

`skills/helix-design/references/executable/` contains one directory per reference. A package uses this boundary:

- `reference.json`: stable ID, atlas base, medium, design problems, title, source/provenance, license/reuse status, evidence labels, terminology, observed choices, transfer, exclusions, demo entry point, expected artifact and verification command.
- `DEMO.md`: concise human guidance and the same-content alternatives or states needed to understand the technique.
- `demo/`: original or license-compatible runnable source with no service required for the bundled path.
- `expected/`: original rendered capture or deterministic machine-checkable artifact. Copyrighted third-party screenshots are not committed.
- `verify`: a portable smoke script or documented command that emits the expected artifact. Optional browser/native runtimes have an explicit unavailable status.

`skills/helix-design/scripts/validate_references.py` validates metadata, package-local relative links, unique IDs, demo entry points and reproducible checks. Its `--complete` mode additionally requires at least 12 references, all six atlas bases and all three media, and opens every bundled demo entry point without network. `tests/test_design_references.py` exercises schema failures, all packaged smoke checks and the aggregate completeness gate; T340 extends that test and produces `references/executable/INDEX.md` only during integration so reference-pack tasks never share an index write.

HelixDesign continues to load only applicable guidance. `SKILL.md` and `references/workflow.md` route by design problem and medium to one or two packages, then record what was observed, what transferred and what the render proved. Live research uses the same evidence and transfer schema when available.

### Evaluation records

`skills/helix-design/evals/` retains the briefs and updates the rubric to use fresh River contexts and independent judges instead of the unavailable `hypercoop ab-eval` command. T350 implements capture/manifests and validates run evidence separately from model execution; native delegation performs generation and judging with fixed model/effort and equivalent inputs. New runner metadata records skill name and source/version, model, effort, context setting, seed where available, verbatim brief, clarification answers, output path, capture command and runtime status. Each HelixDesign run also carries a reference-transfer trace (ID, evidence, observation, transferred decision, same-content alternative and render critique), validated by T350 and audited after unblinding together with a network-disabled run. Pilot and final results live in separate dated result directories with compact manifests and scores. The frozen exit rule is all mandatory evidence, zero blockers and no `loss` per included rival; a loss creates corrections and rerun. Transient bulky outputs may stay under `.hypercoop/local/evaluations/`, but their available evidence and any unavailable checks are named in the tracked result summary.

### Local flagship plug-ins

`skills/helix-luma/scripts/flagship/` is the only registration root for new production-upgrade effects. `registry.py` discovers sibling modules and exposes their declared operations to the existing compositor without edits per added family. `common.py` owns shared numerical conversions, fixture helpers and review metadata. Each remaining module owns a disjoint operation family and declares stable operation IDs, parameter schema, working color space, edge behavior, determinism/tolerance and a versioned local catalog record.

The existing `effects.py` delegates only recognized `flagship.*` operations to the registry; all existing operations and `catalog.json` retain their behavior. Recipes continue using version 1 JSON and relative source paths. New flagship records and examples live beneath the flagship root or `examples/flagship/<family>/`, never as a migration of old external inventory entries.

Each family has its own module and `tests/test_luma_flagship_<family>.py`. Tests use straight sRGB at the PNG boundary and linear premultiplied data for compositing/filtering where applicable. Inputs, masks and expected outputs are explicit. Every fixture has a manifest with origin, license/permission, attribution and generator/seed when procedural; T408's visual review validator rejects missing or incompatible provenance. The three-fixture minimum is meaningful for the effect, not three byte-identical resizes. Visual checks inspect original, previous stage, result and affected region at delivery size and native-resolution critical edges.

`visual_review.py` assembles reproducible contact sheets and a review manifest without replacing human/agent image inspection. The final installed workflow proves that new operations run from a copied skill with Pillow/NumPy and declared optional dependencies only.

### Verification and release

The pilot runs after reference/effect integration and produces findings before the full gate. T501's single integrator writes a correction manifest, adds disjoint fix tasks to `docs/TASKS.md` and atomically adds their IDs to T502's dependencies before completing or releasing T501; T502 never edits the task DAG. Each correction must be completed with independent QA and linked in the final matrix. CI remains read-only and exercises the base environment; broader optional checks run in an isolated local environment and report exact skips. No deployment, merge or default-branch push belongs to the architecture.

Task ownership follows the area tree: reference/effect packages may run concurrently because each writes a unique directory/module, but shared entry points, generated indexes, compatibility documentation and release evidence are integrated only by their named downstream tasks.
