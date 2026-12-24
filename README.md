# HelixSkills

A collection of original agent skills, starting with a workflow for designing distinctive web interfaces.

## Skills

| Skill | What it does |
| --- | --- |
| [Helix Design](skills/helix-design/SKILL.md) | Turns a product brief into a visual direction, compares design options at key decisions, and checks the selected build in the browser. |

### Helix Design

Use it for landing pages, dashboards, product interfaces, portfolios, and redesigns. It starts with the audience and content, then draws on a [six-style atlas](skills/helix-design/atlas/) and [design fundamentals](skills/helix-design/fundamentals/) to develop a direction suited to the brief.

The workflow compares two options at meaningful checkpoints and uses [browser checks](skills/helix-design/verification.md) to review the primary flow, responsive layout, accessibility, and performance. The [evaluation briefs and rubric](skills/helix-design/evals/) are available for testing the skill itself.

## Install

Clone this private repository with an account that has access.

```sh
gh repo clone Helix128/HelixSkills
cd HelixSkills
```

For a fresh installation, copy the entire skill folder into your client's user skills directory. Pick the command for your client.

```sh
# Codex
mkdir -p ~/.codex/skills
cp -R skills/helix-design ~/.codex/skills/

# Claude Code
mkdir -p ~/.claude/skills
cp -R skills/helix-design ~/.claude/skills/
```

If you already have a copy or symlink there, update that installation in place. Start a new session and ask the agent to use `helix-design` on a specific brief.

> Use helix-design to redesign our inventory dashboard for warehouse operators. Compare two directions before building.

## Add a skill

1. Create `skills/<skill-name>/SKILL.md` with `name` and `description` in its YAML frontmatter.
2. Keep the workflow in `SKILL.md` and put supporting files beside it. Link to them with relative paths so the folder can be installed as a unit.
3. Add an entry to the Skills table and try the skill in a clean client session.

The [research notes](.hypercoop/artifacts/) document the sources and synthesis behind Helix Design.
