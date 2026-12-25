#!/usr/bin/env python3
"""Build the static Helix showcase site bundle into an output directory."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
SITE_DIR = REPO_ROOT / "site"
RECIPES_DIR = SITE_DIR / "recipes"
LUMA_DIR = REPO_ROOT / "skills" / "helix-luma"
LUMA_CLI = LUMA_DIR / "scripts" / "luma.py"
RUN_MAREA = LUMA_DIR / "examples" / "local" / "run_marea.py"
MAREA_RECIPES = ("marea-edit.json", "marea-poster.json", "marea-gain.json")
PLUME_DIR = REPO_ROOT / "skills" / "helix-design" / "examples" / "showcase"
INTERFERENCE_HTML = LUMA_DIR / "examples" / "interference.html"
INTERFERENCE_PNG = LUMA_DIR / "assets" / "interference.png"
RENDER_MOTION = SITE_DIR / "motion" / "render.py"
TIDAL_DIR = SITE_DIR / "tidal"

SITE_FILES = (
    "index.html",
    "styles.css",
    "app.js",
    "marea/index.html",
    "marea/marea.css",
    "marea/marea.js",
    "tidal/index.html",
    "tidal/tidal.css",
    "tidal/tidal.js",
    "tidal/preview.webp",
    "fonts/space-grotesk-latin.woff2",
    "fonts/ibm-plex-mono-400-latin.woff2",
)


def reset_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def save_webp(src: Path, dest: Path) -> None:
    with Image.open(src) as im:
        if im.mode not in ("RGB", "RGBA"):
            if "A" in im.getbands() or "transparency" in im.info:
                im = im.convert("RGBA")
            else:
                im = im.convert("RGB")
        im.save(dest, "WEBP", quality=90, method=6)


def copy_tree_verbatim(src_dir: Path, dest_dir: Path) -> None:
    reset_dir(dest_dir)
    for item in src_dir.iterdir():
        target = dest_dir / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)


def run_python(script: Path, *args: str) -> None:
    cmd = [sys.executable, "-B", str(script), *args]
    subprocess.run(cmd, check=True, cwd=str(REPO_ROOT))


def build(out_dir: Path, *, assets_only: bool, strict: bool) -> None:
    out_dir = out_dir.resolve()

    if strict and not assets_only:
        missing = [rel for rel in SITE_FILES if not (SITE_DIR / rel).is_file()]
        if missing:
            raise SystemExit(
                f"build_site: --strict failed, missing required site source files: {', '.join(missing)}"
            )

    out_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = out_dir / "assets"
    recipes_out = out_dir / "recipes"
    plume_out = out_dir / "plume"
    interference_out = out_dir / "interference"

    with tempfile.TemporaryDirectory(prefix="helix-site-build-") as tmp:
        staged = Path(tmp) / "marea"
        run_python(RUN_MAREA, str(staged))

        staged_mask_recipe = staged / "marea-masks-viz.json"
        shutil.copy2(RECIPES_DIR / "marea-masks-viz.json", staged_mask_recipe)
        run_python(
            LUMA_CLI,
            "render",
            str(staged_mask_recipe),
            str(staged / "marea-masks.png"),
            "--backend",
            "cpu",
        )

        run_python(
            LUMA_CLI,
            "render",
            str(RECIPES_DIR / "plume-detail.json"),
            str(staged / "plume-detail.png"),
            "--backend",
            "cpu",
        )

        reset_dir(assets_dir)
        plates = (
            (PLUME_DIR / "desktop.png", "plume-desktop.webp"),
            (PLUME_DIR / "phone.png", "plume-phone.webp"),
            (staged / "plume-detail.png", "plume-detail.webp"),
            (staged / "marea-source.png", "marea-source.webp"),
            (staged / "marea-edited.png", "marea-edited.webp"),
            (staged / "marea-masks.png", "marea-masks.webp"),
            (staged / "marea-gain-cpu.png", "marea-gain.webp"),
            (staged / "marea-poster.png", "marea-poster.webp"),
            (INTERFERENCE_PNG, "interference.webp"),
        )
        for src, name in plates:
            save_webp(src, assets_dir / name)

    shutil.copy2(TIDAL_DIR / "preview.webp", assets_dir / "tidal.webp")
    motion_out = out_dir / "motion"
    reset_dir(motion_out)
    run_python(RENDER_MOTION, str(motion_out))
    motion_steps = json.loads((motion_out / "steps.json").read_text(encoding="utf-8"))["steps"]
    save_webp(motion_out / f"photo-{len(motion_steps) - 1}.webp", assets_dir / "frame-study.webp")

    reset_dir(recipes_out)
    for name in MAREA_RECIPES:
        shutil.copy2(LUMA_DIR / "examples" / "local" / name, recipes_out / name)
    for recipe in sorted(RECIPES_DIR.glob("*.json")):
        shutil.copy2(recipe, recipes_out / recipe.name)

    copy_tree_verbatim(PLUME_DIR, plume_out)

    reset_dir(interference_out)
    shutil.copy2(INTERFERENCE_HTML, interference_out / "index.html")

    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    if not assets_only:
        copy_tree_verbatim(SITE_DIR / "fonts", out_dir / "fonts")
        for rel in SITE_FILES:
            src = SITE_DIR / rel
            if src.is_file():
                dest = out_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument(
        "--assets-only",
        action="store_true",
        help="only build assets, recipes, verbatim showcases, and .nojekyll",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="fail if any required site source files are missing",
    )
    args = parser.parse_args(argv)
    build(args.out, assets_only=args.assets_only, strict=args.strict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
