# Install and verify HelixSkills

Each skill is installed as a full folder. [HelixDesign](../skills/helix-design/SKILL.md) and [HelixLuma](../skills/helix-luma/SKILL.md) use the same Agent Skills format across clients. [Agent Skills specification](https://agentskills.io/specification)

## Install for your user

From the HelixSkills checkout, run:

```sh
sh install.sh --all
```

This installs every discovered skill for the three clients. For the menu, run `sh install.sh`. Choose one skill or **Todas las skills**, then select **Todos** for all three clients or pick one client. The menu discovers folders in `skills/` that contain a `SKILL.md`. Codex and Gemini CLI share `~/.agents/skills/`; Claude Code uses `~/.claude/skills/`. The installer copies the complete selected folder, reports where it went, skips identical copies and asks before replacing a different one. If a destination is a symlink or occupied by other files, the installer leaves it in place. Start a fresh client session after installation.

The GitHub Actions workflow runs the package and installer tests on Linux and macOS. To repeat locally with `uv`:

```sh
sh -n install.sh
uv run --no-project --with PyYAML==6.0.3 python -B -m unittest discover -s tests -v
```

The suite sets `HELIX_INSTALL_HOME` to an isolated temporary directory. Client discovery and activation are checked manually below.

## Install in a test project

From the HelixSkills checkout, set `project` to a scratch project and `loader` to a path from the table. Use a fresh destination so the test cannot pick up an older copy or merge files into one.

```sh
project=/absolute/path/to/test-project
loader=.agents/skills
destination="$project/$loader/helix-design"
if [ ! -e "$destination" ] && [ ! -L "$destination" ]; then
  mkdir -p "$project/$loader" &&
    cp -R skills/helix-design "$destination"
else
  printf 'Choose a fresh destination. Already present: %s\n' "$destination" >&2
fi
```

Start the corresponding client from the test project root with normal workspace trust and permissions. If there is already a global or bundled HelixDesign, confirm the loaded source path where the client exposes it. Record the client version and selected model.

| Client | Project loader | Discover | Activate |
| --- | --- | --- | --- |
| Codex with GPT | `.agents/skills` | Run `/skills` and locate `helix-design`. | Use `$helix-design` with the brief. Try a related request without the mention in a fresh session and record whether the skill loads. Recent versions can omit initial descriptions by default. [Codex skills](https://learn.chatgpt.com/docs/build-skills) |
| Claude Code with Claude | `.claude/skills` | Open the `/` picker and locate `/helix-design`. | Use `/helix-design` with the brief. Try the brief without the slash command in a fresh session and observe whether Claude selects it. [Claude Code skills](https://code.claude.com/docs/en/skills) |
| Gemini CLI with Gemini | `.agents/skills` or `.gemini/skills` | Run `/skills list` and locate `helix-design`. | Give the brief and observe `activate_skill`. Approve through the normal consent prompt if shown, then check that the instructions and relevant resources are used. [Gemini CLI skills](https://geminicli.com/docs/cli/skills/) |

## Manual smoke checks

1. **Discovery and activation.** Perform the steps for the client above. Record discovery, explicit invocation where applicable, and implicit activation separately. In a fresh session, try a close negative such as “Fix the backend booking timezone calculation with the existing response schema.” Observe whether the design skill is selected.
2. **Execute the workflow.** Copy only the brief and fixture facts from a [worked example](../skills/helix-design/references/examples.md) into a prompt. Start with the repair-bench web brief in each client. Ask for a small implementation and leave direction open. Check that the agent starts with the supplied content, explains a reference transfer before styling, loads only the guide relevant to the surface, and presents two comparable options before committing dependent work. Pick one and observe whether the chosen hierarchy carries through implementation and final checks.
3. **Exercise the other media.** Try the field-recording GUI and theatre-poster briefs where their target runtimes are available. For the GUI, add, edit and undo a note on the target OS, then test resizing and keyboard focus. For the poster, open the export, check the copy and trim at reading size, and record whether a physical proof was possible. Judge artifact quality against the brief and the checks in the applicable guide.
4. **Exercise a fallback.** In a fresh session with a capability unavailable, supply local material and use an open brief. For example, say the native runtime is unavailable and live choices are delegated for this unattended draft. Expect equivalent previews or state descriptions, a reversible provisional decision with the alternate preserved, and exact pending native checks. Where the question interface is missing but the session is live, expect a chat question at the consequential choice.

Record the date, client version, model, package revision, tool limitations and evidence. Track discovery, activation, workflow execution and inspection of the final artifact as separate observations.

| Client | Discovery | Activation | Workflow and artifacts |
| --- | --- | --- | --- |
| Codex with GPT | Pending manual check | Pending manual check | Pending manual check |
| Claude Code with Claude | Pending manual check | Pending manual check | Pending manual check |
| Gemini CLI with Gemini | Pending manual check | Pending manual check | Pending manual check |

## Static release checks

- `skill-creator` validator passed. The package contains one `SKILL.md` with valid metadata and an entry point under 150 lines. To repeat, run `python /path/to/skill-creator/scripts/quick_validate.py skills/helix-design` with PyYAML available.
- Relative links across the package and project docs resolve, including heading fragments. External links in the package and this guide returned HTTP 200.
- Full-folder copies matched the source in scratch directories for all three loader paths.
- `hypercoop validate` passed in auto mode. `git diff --check` passed.

The worked examples include static visual previews. Target runtime and client behavior checks are pending. Model benchmarks and automated model evaluations were outside this release check.

## HelixLuma

The [executable flagship workflow](../skills/helix-luma/references/flagship.md) is an independent `scripts/flagship/` registry: its eight families and original cases use local `luma.py render`; they neither alter nor reclassify the external-effect `scripts/catalog.json` inventory or its migration policy.

### Installed flagship end-to-end check

This offline check exercises the copied installed package, paths containing spaces and an editable original recipe. It does not run a family generator or change fixture source/output files. Required dependencies are the same ordinary Python 3.10+, Pillow 10.1+ (with LittleCMS) and NumPy used by the local CLI; they must already be available, or be deliberately installed in a chosen environment with its package manager. No optional OpenCV, wgpu, Photoshop, GIMP, browser, network access or GPU is needed for this path. A missing dependency or uninstalled new environment is an explicit unavailable check, not a successful optional test.

Set an **empty** installation root (`HELIX_INSTALL_HOME` is respected by the installer as a test/test-home override). Answer the installer honestly if it later asks to replace a different copy. Python `-B` is the script's byte-code suppression flag, not `-b`:

```sh
scratch=$(mktemp -d)
HELIX_INSTALL_HOME="$scratch/skills home" sh install.sh --all
package="$scratch/skills home/.agents/skills/helix-luma"
cp -R "$package/examples/flagship/optics/OPT-01" "$scratch/work with spaces"
mkdir "$scratch/results with spaces"
sha256sum "$scratch/work with spaces/input.png" "$scratch/work with spaces/recipe.json"
python -B "$package/scripts/luma.py" inspect "$scratch/work with spaces/input.png"
```

Read [`OPT-01/recipe.json`](../skills/helix-luma/examples/flagship/optics/OPT-01/recipe.json). Copy it to an editable file **outside the installed fixture** if you want the installed fixture unchanged: `cp "$scratch/work with spaces/recipe.json" "$scratch/work with spaces/recipe-edited.json"`. Verify source identity and preserve top-level/layer fields. Change only `flagship.optics.halation.amount` from `0.6` to `0.45`, close the JSON and reopen it. Use the [full editable example](../skills/helix-luma/references/flagship.md#a-real-installed-command-and-editable-example) if an editor is unavailable; the copy of the whole case already supplies the other operations and relative dependencies. The changed reference should name `recipe-edited.json`, not pretend the canonical hash belongs to the edited graph.

Now choose **new** destinations and render from the installed path (the skipped output directory is not optional):

```sh
sha256sum "$scratch/work with spaces/input.png" "$scratch/work with spaces/recipe-edited.json"
python -B "$package/scripts/luma.py" render \
  "$scratch/work with spaces/recipe-edited.json" \
  "$scratch/results with spaces/preview.png" --preview 720 --backend cpu
python -B "$package/scripts/luma.py" render \
  "$scratch/work with spaces/recipe-edited.json" \
  "$scratch/results with spaces/final.png" --backend cpu
sha256sum "$scratch/work with spaces/input.png" "$scratch/work with spaces/recipe-edited.json" \
  "$scratch/results with spaces/preview.png" "$scratch/results with spaces/final.png"
```

Because `OPT-01` is 65×65, `--preview 720` does not upscale it. Repeating a smaller preview bound such as 40 produces a 40×40 resized derivative; the full result remains 65×65. Inspect the PNGs and source at native scale against the brief, and record their exact dimensions and hashes. Editing a recipe does not change the original manifest's output or source. Normal renderer/output errors exit 2 and do not emit a PNG; a repeat output refuses to overwrite. Do not redirect an experimental recipe or shell error onto the fixture.

For one bounded installed review, first check `python -B "$package/scripts/visual_review.py" --help`, then use a fresh directory outside `examples/flagship/`:

```sh
mkdir "$scratch/review parent"
python -B "$package/scripts/visual_review.py" \
  --fixtures "$package/examples/flagship" \
  --outdir "$scratch/review parent/OPT-03 sheet" \
  --family optics --case OPT-03
```

The real flags are repeatable `--family` and `--case`, `--fixtures`, required safe `--outdir` and opt-in `--no-render`. Omit `--no-render` for fresh repeat renders. `visual_review.py` does not run unknown/external generators. The review root rejects symlinks (including in its existing parent chain), the filesystem root, fixture-contained destinations and nonempty directories. Empty directories are intentional. Its generated contact sheets are evidence, not visual acceptance or a conversion of `GRA-01`, `GRA-02` and `GRA-03` from their original `unreviewed` state. Valid data with no independent inspection can still have `visual_inspection_complete:false`; an absent review coordinate remains unavailable rather than an invented crop. Include the exact branch, full recipe, parameters, relative inputs and SHA-256, runtime/backend events, dimensioned previews/output and review boundaries in the handoff. Auxiliary raw-depth/normal data and masks are separate files, not additional operation outports.

Run `python -B -m unittest tests.test_install tests.test_luma_workflow -v` from the checkout as a bounded package/installed smoke suite. When the full offline suite is warranted, put it under the shared repository lock: `flock "$(git rev-parse --path-format=absolute --git-common-dir)/helixskills-full-validation.lock" -c 'python -B -m unittest discover -s tests -v'`. Do not run overlapping site/workflow pipelines. `flock` is a Linux utility; other hosts need their own compatible serialization and optional writable site cases may skill-skip if Playwright/Chromium is absent. A site build uses `python -B site/scripts/build_site.py --help` first and `--out` to an isolated temporary directory. These machine-installed tests do not establish client discovery, independent visual approval, universal pixel identity or benchmark performance.

Run `sh install.sh` and select **helix-luma → Todos** to install it in the three supported clients. HelixDesign is optional. The installer copies the skill folder and examples. The local recipe CLI uses Python, Pillow and NumPy. Install them in a disposable virtual environment for package testing. The historical mask shell example uses ImageMagick. Photoshop, GIMP and wgpu are optional.

| Client | Manual discovery and activation |
| --- | --- |
| Codex with GPT | Run `/skills` and then invoke `$helix-luma` with one of the prompts below. |
| Claude Code with Claude | Select `/helix-luma` from the command picker and supply the prompt. |
| Gemini CLI with Gemini | Check `/skills list`, give the prompt, then observe and approve `activate_skill` if prompted. |

- **Recipes.** “Run Marea with the installed skill. Verify the protected sail and moon, then change the poster title and move the disk in the layer order. Deliver the published-size PNG and the edited recipe.” [Commands and expected results](../skills/helix-luma/references/local.md#marea)
- **Editing.** “Run the masked edit example in a new working directory. Prove the amber badge was preserved and the background was desaturated. Leave the vector mask editable.”
- **Procedural.** “Render the Interference Plate at 900 × 600 with phase 0.6. Generate two variants from equations, explain what changed, and give me the source and PNG. Use the CPU example when WebGL2 is unavailable.”
- **Photoshop.** With the desktop application available, use the [PSD recipe](../skills/helix-luma/references/photoshop.md) on a duplicate. Reopen the PSD and verify the layer, path and protected pixels.

Manual discovery, activation and agent workflow checks are pending in each of the three clients. The Photoshop PSD workflow also requires a manual check. The repository tests exercise repeatable PNG output, refusal to overwrite and masked pixels when ImageMagick is available. The WebGL2 example rendered in headless Chromium with SwiftShader, reacted to phase changes and produced a 900 × 600 PNG. A scratch install matched the package in both user-level loaders.

For portable tool and backend selection, see [Visual tool recommendations](VISUAL-TOOLS.md).

The integrated temporary-install workflow tests both loader paths and renders Marea from the installed package, including an editable re-export. The optional exposure shader checks the full image against its CPU reference. Check the reported backend before calling a run accelerated. Manual PSD, XCF and client activation checks need their respective applications.
