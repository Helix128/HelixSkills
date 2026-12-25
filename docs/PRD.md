## Objective
Make HelixDesign a portable Agent Skill for original, high-craft web, native GUI, and static visual design. It should work through the brief, reference research, exploration, comparison, synthesis, implementation, critique and handoff using the capabilities of the current agent.

## Scope
HelixLuma adds reproducible local image editing, layered composition and an executable effect catalog to the HelixSkills suite. The editor integrations are optional.

HelixDesign uses one skill package for Codex with GPT, Claude Code with Claude, and Gemini CLI with Gemini. The first release covers web, native GUI, and static visual design with one worked example each. Game UI is a research and technique area for GUI and interactive work, including Nintendo and Atlus examples. The historical web-only criteria below describe the earlier release.

## Out of Scope
Shipping a production site, app, or game as part of the skill. The original HelixDesign discovery phase delivered research and contracts. Model benchmarks and automated evaluation runs against models are excluded, including the earlier comparison plan in AC-106.

## User Stories
- As a designer-developer, I want ranked references with concrete, transferable design principles, so I can encode them in a skill.
- As a skill author, I want a catalog of AI-slop tells and their antidotes, so the skill avoids generic output.

## Edge Cases
- Unverifiable claims must be flagged, not asserted.
- Dead links or paywalled sources must be noted.

## Acceptance Criteria
- AC-001: Brand artifact covers at least 25 brands, each with URL, signature traits and one transferable principle.
- AC-002: Designer artifact covers at least 25 designers/studios with portfolio URLs and what to learn from each.
- AC-003: Skills artifact lists at least 20 existing design skills/prompts/rule sets with source URL, strengths, weaknesses and a ranking.
- AC-004: Foundations artifact covers at least 10 movements/books/systems and a catalog of at least 15 AI-slop tells with antidotes.
- AC-005: Craft artifact covers type, color, motion, layout, tooling and at least 10 inspiration sources.
- AC-006: Synthesis gives top-5 existing skills verdict, gaps, and a skill architecture proposal grounded in artifacts T001-T005.

The original web release established `skills/helix-design/` and drew on .hypercoop/artifacts/T001-T008. Keep the skill's wording original and cite the sources of its transferable principles.

- AC-101: SKILL.md has valid frontmatter (name, description), is under 150 lines, and defines a brief-first protocol (subject, audience, one owned asset before any style) plus a render-and-critique loop of at most 3 rounds.
- AC-102: axes.md defines seeded constraint axes (base, material, culture, type, color-logic, layout, motion) with at least 6 values each, a rule of one dominant base plus at most one borrowed trait, and a recent-bases exclusion list mechanism.
- AC-103: atlas/ has at least 6 base files (Swiss rigor, editorial, brutalist, product-geometry, immersive/WebGL, craft-restraint), each with 2-3 references, transferable principles, what not to copy, and evidence labels carried from the artifacts.
- AC-104: fundamentals/ has type, grid, color (OKLCH), motion and imagery files in original wording, each with concrete rules and numbers.
- AC-105: floor.md lists a11y, performance and browser-support rules with @supports fallbacks per T007; slop-check.md lists at least 20 AI tells each with an antidote, framed as a post-check only, plus a convergence check procedure.
- AC-106: evals/ has at least 8 varied briefs and a scoring rubric (tell count, floor violations, cross-output diversity) for blind A/B against frontend-design, impeccable and taste-skill.
- AC-107: Every file referenced from SKILL.md exists; no file contradicts another on axes names.
- AC-108: For interactive site builds, ask focused questions about missing goals, content and dev constraints, then let the developer choose between two comparable previews at direction, primary flow and polish checkpoints, bundling or skipping decisions that do not apply.
- AC-109: Before handoff, run repeatable checks against the chosen build, including the primary flow, responsive layout, accessibility and performance. Report failures, unavailable checks and aspects that need manual review.

**Cross-agent release**

- AC-110: Research records skill-format and authoring requirements and concrete cases from web, native GUI, game UI and static design. Each selected case identifies its source, evidence type, transferable technique and a limitation. Craft guidance covers color theory, the 12 animation principles, Material Design, skeuomorphism, and translucent materials.
- AC-111: One Agent Skills package keeps its entry point below 150 lines and uses valid metadata and relative links. Document discovery and activation for the three target clients. Searching, visual inspection, asking and verification each have a fallback when the current client lacks the capability.
- AC-112: For open directions, collect brief-led references before fixing style, compare two distinct approaches at comparable fidelity, and capture the chosen direction and compatible techniques to carry forward. Ask the user at meaningful direction, interaction, or polish checkpoints. For unattended work, choose and label a reversible provisional direction within the brief. Preserve already-made decisions and resolve blocking requirements before dependent work.
- AC-113: Include one end-to-end worked example each for web, native GUI, and static design. Each applies the shared workflow, explains one transferable craft decision and includes checks for its medium. Native GUI guidance includes game UI placement relative to the fictional world, without importing a game's assets, layout, or visual identity.
- AC-114: Run static package validation and provide manual client smoke instructions for discovery, activation, and workflow execution. Record observed or pending status per client. A model run happens only through manual use. Keep artifact verification tied to the actual surface and report any unrun checks.

**HelixSkills installer**

- AC-115: A local terminal menu discovers skills from `skills/` and installs the full selected folder for Codex, Claude Code, Gemini CLI or all three. Identical installs are skipped, different copies require confirmation, and a failed update preserves the previous copy.
- AC-116: GitHub Actions validates the package and exercises the installer with temporary destinations on Linux and macOS on each pull request. The job needs only repository read access.

The rollback test forces the final move to fail after the previous copy has been staged. This makes the failure repeatable on both runners without changing filesystem permissions or touching a real install.

**HelixLuma**

- AC-117: A portable `helix-luma` skill guides local, non-generative image editing with editable vector region definitions and reproducible, protected originals. It includes a runnable masked edit and an optional Photoshop UXP path for layered PSD.
- AC-118: The skill teaches procedural image creation from equations and explicit parameters. Include a CPU PNG renderer and a WebGL2 shader example, with instructions for verifying their results and using the CPU path when WebGL2 is unavailable.
- AC-119: The existing installer discovers HelixLuma for all three clients. Verify the package, CPU export and runnable examples, and document manual client and Photoshop checks.
- AC-120: HelixDesign and HelixLuma each have an on-demand, independently usable tool guide based on primary documentation. Each guide explains tool selection by deliverable, runtime trade-offs, fallbacks and verification. Repository documentation gives a portable decision procedure for the current session, without storing a workstation inventory.
- AC-121: A discoverable installer can install every packaged skill for all supported clients using `sh install.sh --all`, while preserving per-client and single-skill choices, per-copy confirmation and rollback behavior.
- AC-122: The GitHub README describes the suite, gives a short copyable installation command, shows representative images from both skills, and links to detailed illustrated examples, compatibility and contributor documentation. The examples identify design previews and reproducible image outputs.

**HelixLuma local recipes**

- AC-123: From the installed skill, inspect an input, render a versioned JSON recipe to preview and PNG export, reopen it, change text or an operation, reorder layers and export again without writing to sources. Compose image, raster graphic, text and geometric layers with masks, crop, transforms, blend modes and layer styles.
- AC-124: EXIF orientation precedes pixel coordinates, embedded ICC is converted to tagged sRGB, alpha processing avoids transparent fringes, and zero-coverage pixels in a protected area are preserved exactly in normalized RGBA, including hidden RGB, before unrelated layering or preview resizing. Preview and export share the full-size render before resizing.
- AC-125: Local controls cover tone and color, blur, sharpening, denoise, clone and localized repair, distortion, texture and layer styles. Each distinct entry of the supplied Photoshop and GIMP inventory resolves to a tested local recipe, a tested approximation with its limits, or a named external dependency with a verification route.
- AC-126: Backend research and implementation validate supported operations, format, numeric precision, limits and readback. Select a backend using end-to-end timings on the runtime device and report the backend and reason, using an independent CPU implementation for fallback. Compare supported backends with declared tolerances.
- AC-127: Reproduce included edit and collage exports, exercise recipe changes and protect source files. Validate temporary installs and use independent executable QA for each task. Record available and pending hardware, native editor and manually operated client checks. A CPU-only run must pass the fallback checks and may skip the real-GPU dispatch test. Run the real-GPU test separately when a suitable adapter and runtime are available.
- AC-128: Keep a distinctive, reproducible showcase for each skill. HelixDesign ships an original visual demo with a rendered preview and a documented design decision. HelixLuma ships editable worked examples with matching rendered previews that make edits, layer decisions and procedural effects visible. Astra 6.3 directs visual design for both.

**HelixSkills Game UI demo site (previous release)**

The criteria in this section record the previous release. The AMOLED showcase update defines the current release.

- AC-129: A reproducible static site pipeline in `site/` uses `skills/helix-luma/scripts/luma.py` and versioned JSON recipes (`site/recipes/`) to generate optimized WebP specimen assets (including Marea's mask overlay and Plume's `UM` overlap detail crop) and assemble the full static bundle (`/`, `/marea/`, `/plume/`, `/interference/`) while keeping `/plume/` and `/interference/` faithful to the repository originals.
- AC-130: The hub (`site/index.html`, `site/styles.css`, `site/app.js`) implements an original Kinetic Stage Select inspired by HelixDesign's Game UI principles (Atlus-style immediate pose and composition shift on selection plus Nintendo-style minimal non-diegetic HUD). Clicking or using keyboard controls (`1`/`2`/`3`, arrow keys, Tab/Enter) updates the active stage pose, diagonal graphic framing, and reactive OKLCH colorimetry across all three themes (Plume, Marea, Interference Plate) with verified WCAG 2.x AA contrast (4.5:1 body, 3:1 UI) in every theme, interactive Marea before/after and mask inspection, live WebGL2 Interference Plate warp with static fallback, and a copyable install command.
- AC-131: The Marea studio (`site/marea/index.html`, `site/marea/marea.css`, `site/marea/marea.js`) shares the Game UI visual grammar and provides a 3-mode interactive comparison bench (`Grade`, `Protected masks`, `+0.6 EV exposure`) with pointer drag and keyboard slider, editable poster layer anatomy, inspectable JSON recipes, and copyable local CLI commands.
- AC-132: Automated verification (`tests/test_site.py`) builds the site into a temporary directory, computes WCAG 2.x contrast ratios across all three reactive themes, and runs Playwright + Chromium checks across `/`, `/marea/`, `/plume/`, and `/interference/` at `1440×900` and `390×844` confirming zero console/network errors, zero horizontal overflow, primary interactive flows, keyboard navigation, silent behavior (no audio), and `prefers-reduced-motion: reduce`.

**AMOLED showcase update**

- AC-136: The hub uses the approved Proof Sheet composition and type with a pure black ground and high-contrast warm controls. Plume, Last Train, and Tidal Atlas open from a keyboard-operable index. The preview alone reveals directionally, supports immediate repeated selection and changes instantly in reduced motion. The existing install action remains available.
- AC-137: Last Train turns a documented original still of an immobile train and station into a cinematic still through several individually legible, cumulative and reproducible HelixLuma layers for depth of field, light, and color. Visitors step manually, compare with the previous frame or original, and inspect affected regions. Regional masks preserve zero-coverage pixels in the linear render and in decoded lossless exports. The effect transition stays within the photograph, and the ZIP reproduces the edits offline.
- AC-138: Tidal Atlas replaces Interference Plate in the showcase. Its fictional coast has depth contours, particles carried by a vector field, movable flow sources, pause and keyboard controls. It starts still in reduced motion and provides a static preview when rendering is unavailable. Plume and Interference retain their original direct routes.
- AC-139: The strict static build and site checks cover all routes, the new assets and recipes, input, contrast, mobile layout, and reduced motion. No model benchmarks. Publish the verified static bundle to the existing GitHub Pages channel and check the public routes.

**HelixLuma region selection**

- AC-140: The installed skill exposes a portable connected-color wand with seed points, tolerance and feathering. It also exposes optional OpenCV GrabCut assisted by a user-provided region and foreground/background cues. Both methods compose with existing raster and geometric masks and can export an editable PNG from a JSON selection recipe.
- AC-141: Last Train visibly identifies stages that use the wand and assisted selection. The download includes their selection recipes and materialized masks. The static build and downloaded photo recipes work with base dependencies, and protected pixels remain unchanged.
- AC-142: Verify selection continuity, mask composition, invalid inputs, optional backend behavior, download reproduction, protected pixels, the static site and GitHub Pages. Last Train replaces Frame Study at `/marea/` with distinct stages for selective exposure, focus, paint, window light, headlamps, wet-surface light and print finish. Each step provides an inspectable region and actual tool details. The focus step also exposes its reviewed relative depth map. The portable test environment verifies the missing OpenCV message. The optional-backend test environment verifies real GrabCut.

**Game UI massive reference research for HelixDesign**

- AC-133: Parallel research artifacts (`T012`–`T023` under `.hypercoop/artifacts/`) cover 14 game UI aesthetics with at least 10 verified entries per aesthetic (Minimalista, Maximalista, Diegética/Homodiegética, No-diegética/Heterodiegética, Espacial, Meta, Editorial/Tipográfica, Brutalista/Industrial/CRT, Sci-Fi Táctico/Holo, Fantasía Ornada/Skeumórfica, Pixel Art/Retro, Acuarela/Analógica/Hand-crafted, Pop-Kinetic/Neo-Tokyo, and Glass/Translúcida), separating UI placement (`diegetic`, `non-diegetic`, `spatial`, `meta`) from narrative voice (`homodiegetic`, `heterodiegetic`), with observable UI traits, transferable mechanism, source URL, and evidence labels (`[S]`, `[I]`, `[U]`), without committing copyrighted screenshots or bypassing anti-bot gates.
- AC-134: Synthesis artifact `.hypercoop/artifacts/T024.md` compiles a deduplicated Top 100 global ranking of exemplary game UIs scored explicitly across legibility, aesthetic cohesion, immersion/diegesis, and responsiveness/motion, cross-referenced against all 14 aesthetics with overlap flags and primary source notes (explicitly documenting any blocked sources such as `gameuidatabase.com`'s Cloudflare challenge).
- AC-135: Progressive reference pack under `skills/helix-design/references/game-ui/` integrates the distilled aesthetic guides, Top 100 index, and transferable web/GUI/static mechanisms, linked briefly from `skills/helix-design/references/native-gui.md`, without modifying `SKILL.md`, `axes.md`, `atlas/`, `site/`, or committing copyrighted images.

- AC-143: HelixLuma documents a visual review for photographic edits. Review the original, previous stage, mask and result at delivery size and at native resolution around critical edges. Color and added light must fit the scene. Keep texture, believable light direction and justified reflections. The renderer's pixel and reproducibility checks are separate evidence from visual review. HelixLuma ships an optional local helper for producing an inspectable relative-depth PNG and documents when to use and review it with classical masks.
