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
