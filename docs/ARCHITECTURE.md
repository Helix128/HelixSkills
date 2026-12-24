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
