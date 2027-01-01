# HelixSkills

A suite of portable agent skills for creative and technical workflows. Install a single skill or the full suite in **Codex**, **Claude Code**, and **Gemini CLI**.

| [HelixDesign](skills/helix-design/SKILL.md) | [HelixLuma](skills/helix-luma/SKILL.md) |
| :--- | :--- |
| ![Plume, an ultramarine interactive print with original vermilion betta artwork](skills/helix-design/examples/showcase/desktop.png) | ![Marea: the same moonlit tide before and after a selective color grade](skills/helix-luma/examples/local/previews/comparison.png) |
| Develop a visual direction from real content, compare alternatives, and verify the selected design. | Automate regional image edits and render procedural images from geometry, equations, or shaders. |
| [Open Plume](skills/helix-design/examples/showcase/index.html) · [Worked examples](skills/helix-design/references/examples.md) | [Eight flagship families / 24 editable original cases](skills/helix-luma/references/flagship.md) · [Marea](skills/helix-luma/references/local.md#marea) · [CPU and GLSL rendering](skills/helix-luma/references/procedural.md#worked-example--interference-plate) |

## Install

With [GitHub CLI](https://cli.github.com/) authenticated to an account with access, copy and run:

```sh
gh repo clone Helix128/HelixSkills && cd HelixSkills && sh install.sh --all
```

Already in the checkout? Run `sh install.sh --all` for the full suite or `sh install.sh` to choose skills and clients from the menu. Open a fresh client session after installing.

> [!TIP]
> The installer copies packages from the checkout and asks before replacing a different installed copy. Codex and Gemini CLI share `~/.agents/skills/`. Claude Code reads `~/.claude/skills/`.

## Try a skill

- **HelixDesign:** “Use `helix-design` to design the booking flow around this slot list. Compare an appointment-first option and a repair-first option with the same content.”
- **HelixLuma:** “Use `helix-luma` to edit only the background of this image. Keep an editable vector mask and show the before and after.”
- **Original local effects without an editor:** [choose an optics, color, bokeh, texture, print, relighting, stylize or procedural case](skills/helix-luma/references/flagship.md), copy it to a writable directory, edit its versioned JSON and run `python -B scripts/luma.py render recipe.json output.png --preview 720 --backend cpu` from the installed skill. Hand off recipe, inputs, previews, outputs and SHA-256 evidence. Keep unresolved original grain reviews, unavailable coordinates and unmeasured 2 MP optics stress explicit; a CPU render is not universal artistic approval.

Each skill is independently installable. A direction developed with HelixDesign can serve as the brief for a HelixLuma edit or procedural asset. The separate `flagship/` executable registry leaves the existing external-effect inventory and migration policy untouched.

## Guides

- [Client setup and verification](docs/COMPATIBILITY.md)
- [Visual tools for CPU and GPU environments](docs/VISUAL-TOOLS.md)
- [Adding a skill](docs/ADDING-SKILLS.md)
