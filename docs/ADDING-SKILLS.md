# Adding a skill

Each skill is a self-contained [Agent Skills package](https://agentskills.io/specification). The installer finds packages directly under `skills/`.

1. Create `skills/<skill-name>/SKILL.md`. Use a lowercase, hyphenated folder name and a matching `name` in the YAML frontmatter. Write a `description` that tells the agent when to activate the skill.
2. Keep the default workflow in `SKILL.md`. Put optional guides in `references/`, runnable demonstrations in `examples/`, and supporting images in `assets/` as needed. Keep package links relative so the files work after installation in any client.
3. Add the skill to the [README](../README.md). For visual examples, add meaningful alt text and distinguish the intended design from an executed and verified deliverable. Include reproduction steps where available.
4. Run the package and installer tests from the repository root. They discover all packages and use temporary installation destinations. Preserve frontmatter and relative package references; the installer copies the entire package, not merely `SKILL.md`. In particular, verify schema, demo, evidence, `references/executable/INDEX.md` and all files reached by relative links.

```sh
sh -n install.sh
uv run --no-project --with PyYAML==6.0.3 python -B -m unittest tests.test_install -v
uv run --no-project --with PyYAML==6.0.3 python -B -m unittest discover -s tests -v
```

## Inspect a real clean installation

`install.sh` accepts no arguments for the menu or exactly `--all`; it does not accept `--dest`, `--yes` or `--no-build`. `HELIX_INSTALL_HOME` redirects the supported loader roots. The following copy gives the source path spaces, writes both loader copies to another path with spaces, and never redirects an existing installation:

```sh
scratch=$(mktemp -d "$HOME/helix-install.XXXXXX") || exit
cp -R . "$scratch/source checkout"
HELIX_INSTALL_HOME="$scratch/installed home" \
  sh "$scratch/source checkout/install.sh" --all
package="$scratch/installed home/.agents/skills/helix-luma"
```

Each skill must have valid frontmatter and be self-contained. Follow and resolve **all** relative links in `SKILL.md`, including references, examples and assets. Compare packaged file hashes and copy inputs into a separate working directory; do not overwrite installed fixture files. `tests.test_install.RealInstalledWorkflowTest` performs these checks through the real installer and hashes both loader copies against the copied sources.

For an actual installed CLI/demo from a different working directory, use a fresh result path (normal renderer errors return 2 and an existing output is not silently replaced):

```sh
mkdir "$scratch/unrelated cwd"
cd "$scratch/unrelated cwd"
python -B "$package/scripts/luma.py" catalog counts
python -B "$package/scripts/luma.py" inspect \
  "$package/examples/flagship/optics/OPT-01/input.png"
python -B "$package/scripts/luma.py" render \
  "$package/examples/flagship/optics/OPT-01/recipe.json" \
  "$scratch/OPT-01 copy.png" --preview 40 --backend cpu
python -B "$package/examples/local/run_marea.py" "$scratch/Marea demo"
python -B "$package/examples/interference.py" "$scratch/interference.png" \
  --width 360 --height 200 --phase 0.6
```

`Marea` takes a **new** positional output directory; `--gpu` is an optional exposure check, not a requirement. `Interference` likewise takes a new PNG path and bounded width/height/phase flags; if its output is inside the installed package, use a separate destination so the package remains unchanged. A safe flagship builder explicitly names the fixture, frozen seed and output root, for example:

```sh
python -B "$package/examples/flagship/optics/generate.py" \
  --fixture OPT-01 --seed 101 --out "$scratch/generated fixtures"
python -B "$package/scripts/visual_review.py" \
  --fixtures "$package/examples/flagship" \
  --outdir "$scratch/OPT-03 review" --family optics --case OPT-03
```

The builder/report remains evidence for inspection, not independent visual approval. The installed fixture hash must stay unchanged. Run `python -B script.py --help` for its actual supported interface rather than assuming options from another command; the top-level Luma commands are `inspect`, `mask`, `render` and `catalog`, with `--help` supported by the first three. Local CLI illumination, color, masks that do not require OpenCV and other CPU algorithms do not become unavailable merely because an optional GPU or editor is absent.

## Executable corpus and explicit index opt-in

HelixDesign's offline corpus is **12** `reference.json` packages under `references/executable/` (six bases, two packages per base; three media, four packages per medium). It is separate from HelixLuma's twelve flagship fixtures.

```sh
cd "$scratch/source checkout"
design=skills/helix-design
root="$scratch/corpus copy"
cp -R "$design/references/executable" "$root"
find "$root" -type f -exec chmod a-w {} +
python -B "$design/scripts/validate_references.py" \
  --root "$root" --complete --initial-corpus \
  --report "$scratch/corpus report.json"
```

Every `--root` owns **its own** schema and canonical `INDEX.md`; it is not a report/output directory. Required commands run on isolated copies and deliver declared outputs to private scratch paths; they do not write validation reports under the selected package. `--report` is the explicit report destination. Hash all input files before and after; the focused tests mark every copied corpus file read-only and assert that both that copy (without index opt-in) and the installed original stay byte-identical.

Validation does **not** implicitly generate an index, and does not infer it from `--report`. After a successful validation, opt in deliberately for the intended root:

```sh
python -B "$design/scripts/validate_references.py" \
  --root "$root" --generate-index --report "$scratch/index report.json"
```

This writes only the canonical `"$root/INDEX.md"` after its checks succeed. Its generated table lists ready packages whose required checks have run and passed. Required verification itself is a passing criterion; optional-offline availability is recorded separately. The maintained source index also has manually curated problem routes and historical observed results: an explicit source-index regeneration replaces that generated section, so preserve/reconcile the documented curated sections rather than losing or relabeling old evidence. `HEAD` need not be regenerated during every installation. Use `--skip-run` only for structural diagnostics; it is not a passing runtime or `--complete` gate.

## Dependencies, serialization and limits

Python 3, PyYAML 6.0.3 (CI pin), Pillow and NumPy are the tested base dependencies; Luma declares `Pillow>=10.1` and `numpy>=1.24`. Install dependencies only in a selected isolated environment from known requirements/cache. Do not invent unpinned downloads as offline proof. The CI workflow installs its pinned requirements and only runs local validation; it deploys nothing and has read-only repository contents permission.

OpenCV/`cv2` enables optional GrabCut; it is not in `requirements.txt` and must be installed explicitly in that environment. Without it, GrabCut is an explicit skip, while the other available CPU algorithms still run. wgpu additionally needs a suitable physical GPU, not merely a Python import. Playwright additionally needs a working Chromium launch. Module discovery alone is not a GPU/browser pass. Measure these capabilities and report exact skips; do not download browsers or convert CPU fallback into accelerated success.

A full local Linux run must be serialized and use a short home temporary root (some Unix socket paths otherwise exceed their length limit):

```sh
cd /absolute/path/to/HelixSkills
TMPDIR=$(mktemp -d "$HOME/helix-tests.XXXXXX") || exit
export TMPDIR
flock -w 1800 "$(git rev-parse --path-format=absolute --git-common-dir)/helixskills-full-validation.lock" \
  python -B -m unittest discover -s tests -v
```

Use the literal full command above; do not shorten it to the focused installer tests or replace the existing gate. `flock` is Linux-specific here: macOS CI executes the suite serially in its own checkout, while Windows/PowerShell portability is **not verified by this task**. Existing 90-second CLI validation, 45-second optional command, 30-second required reference execution and 15-second optional probe budgets remain unchanged; no group lifecycle/budget values or performance claims are changed. Optional render/network/GPU/browser availability is environment-specific, not universal evidence. A clean install and passing required checks are not proof of network isolation, independent visual review, client discovery, hardware acceleration or release acceptance.

Use the [compatibility guide](COMPATIBILITY.md) to check discovery and activation manually in each client. Record what was observed and what still needs checking.
