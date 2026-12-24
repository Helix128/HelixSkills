# Adding a skill

Each skill is a self-contained [Agent Skills package](https://agentskills.io/specification). The installer finds packages directly under `skills/`.

1. Create `skills/<skill-name>/SKILL.md`. Use a lowercase, hyphenated folder name and a matching `name` in the YAML frontmatter. Write a `description` that tells the agent when to activate the skill.
2. Keep the default workflow in `SKILL.md`. Put optional guides in `references/`, runnable demonstrations in `examples/`, and supporting images in `assets/` as needed. Keep package links relative so the files work after installation in any client.
3. Add the skill to the [README](../README.md). For visual examples, add meaningful alt text and distinguish the intended design from an executed and verified deliverable. Include reproduction steps where available.
4. Run the package and installer tests from the repository root. They discover all packages and use temporary installation destinations.

```sh
sh -n install.sh
uv run --no-project --with PyYAML==6.0.3 python -B -m unittest discover -s tests -v
```

Use the [compatibility guide](COMPATIBILITY.md) to check discovery and activation manually in each client. Record what was observed and what still needs checking.
