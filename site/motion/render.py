#!/usr/bin/env python3
"""Render the Motion Study frames and their editable HelixLuma recipes."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "skills" / "helix-luma" / "scripts"))
import luma
import effects

WIDTH, HEIGHT = 1350, 900
SIZE = (WIDTH, HEIGHT)
AUTHOR = "Vladimir Kudinov"
SOURCE_URL = "https://commons.wikimedia.org/wiki/File:Vintage_car_parked._(Unsplash).jpg"

# Coordinates trace the parked car in the 1100×733 oriented preview.
def subject_mask():
    scale = WIDTH / 1100
    image = Image.new("L", SIZE, 0)
    draw = ImageDraw.Draw(image)
    points = [
        (441, 543), (443, 434), (447, 419), (457, 409), (476, 400),
        (493, 398), (500, 340), (507, 315), (518, 307), (542, 303),
        (730, 303), (776, 306), (791, 311), (800, 323), (814, 385),
        (840, 389), (852, 396), (861, 400), (878, 414), (884, 431),
        (887, 553), (881, 574), (881, 629), (874, 643), (834, 644),
        (823, 632), (820, 614), (508, 612), (503, 631), (498, 643),
        (454, 642), (444, 635), (442, 578), (438, 566)
    ]
    draw.polygon([(round(x * scale), round(y * scale)) for x, y in points], fill=255)
    return image.filter(ImageFilter.GaussianBlur(1.5))


def masks(source):
    subject = np.asarray(subject_mask(), dtype=np.float32) / 255
    yy, xx = np.mgrid[:HEIGHT, :WIDTH]
    x, y = xx / WIDTH, yy / HEIGHT
    rgb = np.asarray(source.convert("RGB"), dtype=np.float32) / 255
    luminance = rgb @ np.array([.2126, .7152, .0722])
    background = 1 - subject

    # Each map is coverage, with a hard zero in protected areas.
    environment = background * .92
    distant = np.clip((.75 - y) / .25, 0, 1)
    near_corners = np.clip((y - .77) / .15, 0, 1) * np.clip(abs(x - .5) / .38, 0, 1)
    focus = np.maximum(distant, near_corners) * background
    shadow = np.clip((.62 - luminance) / .42, 0, 1) * background
    foliage = np.clip((.53 - x) / .28, 0, 1) * np.clip((.72 - y) / .24, 0, 1) * background
    vehicle = subject * np.clip((luminance - .12) / .35, 0, 1) * .82

    lights = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    for cx, cy, rx, ry in [(.429, .603, .039, .048), (.463, .603, .039, .048),
                            (.744, .597, .039, .048), (.777, .597, .039, .048)]:
        distance = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
        lights = np.maximum(lights, np.clip((1.4 - distance) / 1.2, 0, 1))
    lights *= .75
    edges = np.clip((np.hypot((x - .57) * 1.2, (y - .58)) - .27) / .38, 0, 1) * background
    return [environment, focus, shadow * .8, foliage * .8, vehicle, lights, edges * .8]


STEPS = [
    ("Original", "A parked vintage car photographed in daylight.", "Original photograph"),
    ("Blue hour", "Lower the surroundings into a deeper evening exposure.", "Environment"),
    ("Set the depth", "Soften the distant street and near corners while the car stays crisp.", "Background and foreground"),
    ("Cool the shadows", "Push the darker surroundings toward a cool cinema palette.", "Background shadows"),
    ("Warm the foliage", "Bring a warm directional light into the foliage at left.", "Left foliage"),
    ("Sculpt the car", "Lift the body and grille against the darkened street.", "Car body and chrome"),
    ("Light the lamps", "Add a warm practical-light glow over the headlamps.", "Headlamps and immediate surroundings"),
    ("Finish the frame", "Deepen the frame edges and concentrate attention on the car.", "Outer surroundings"),
]

OPS = [
    {"op": "exposure", "ev": -1.6},
    {"op": "box_blur", "radius": 8},
    {"op": "color_balance", "red": -.025, "green": .008, "blue": .055},
    {"op": "color_balance", "red": .085, "green": .025, "blue": -.045},
    {"op": "exposure", "ev": .7},
    {"op": "color_balance", "red": .28, "green": .10, "blue": -.015},
    {"op": "exposure", "ev": -.65},
]

def build(out):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="motion-study-") as tmp:
        work = Path(tmp)
        shutil.copyfile(ROOT / "source.jpg", work / "source.jpg")
        source = Image.open(work / "source.jpg")
        if source.size != SIZE:
            raise ValueError(f"Source must be {WIDTH}×{HEIGHT}")
        regional_masks = masks(source)
        ops = []
        prior = None
        for index, (op, mask) in enumerate(zip(OPS, regional_masks), 1):
            # Zero coverage must be preserved in the render and the lossless WebP.
            coverage = np.rint(np.clip(mask, 0, 1) * 255).astype(np.uint8)
            if not np.any(coverage == 0) or not np.any(coverage > 0):
                raise ValueError(f"Mask {index} must contain protected and affected pixels")
            mask_image = Image.fromarray(coverage)
            mask_image.save(work / f"mask-{index}.png", optimize=True)
            mask_image.save(out / f"mask-{index}.webp", "WEBP", lossless=True, method=6)
            ops.append({**op, "mask": f"mask-{index}.png"})
            recipe = {"version": 1, "size": list(SIZE), "layers": [
                {"type": "image", "path": "source.jpg", "operations": ops.copy()}
            ]}
            (work / f"step-{index}.json").write_text(json.dumps(recipe, indent=2) + "\n", encoding="utf-8")
            if prior is None:
                prior, _ = luma.render({"version": 1, "size": list(SIZE), "layers": [
                    {"type": "image", "path": "source.jpg"}
                ]}, work, "cpu")
                luma.png_image(prior).convert("RGB").save(
                    out / "photo-0.webp", "WEBP", lossless=True, method=6)
            if op["op"] == "exposure":
                changed = prior.copy()
                changed[..., :3] = np.clip(changed[..., :3] * (2 ** op["ev"]), 0, 1)
            else:
                changed = effects.apply(prior, op, work)
            fraction = luma.coverage(f"mask-{index}.png", work, list(SIZE))[..., None]
            result = luma.straight(luma.premultiply(changed) * fraction +
                                   luma.premultiply(prior) * (1 - fraction))
            result[coverage == 0] = prior[coverage == 0]
            if not np.array_equal(prior[coverage == 0], result[coverage == 0]):
                raise AssertionError(f"Step {index} altered pixels outside its mask")
            if np.array_equal(prior, result):
                raise AssertionError(f"Step {index} produced no change")
            previous_rgb = np.asarray(Image.open(out / f"photo-{index - 1}.webp").convert("RGB"))
            photo = luma.png_image(result).convert("RGB")
            photo.save(out / f"photo-{index}.webp", "WEBP", lossless=True, method=6)
            decoded_rgb = np.asarray(Image.open(out / f"photo-{index}.webp").convert("RGB"))
            if not np.array_equal(previous_rgb[coverage == 0], decoded_rgb[coverage == 0]):
                raise AssertionError(f"Step {index} changed protected pixels in its WebP export")
            prior = result
        metadata = {
            "width": WIDTH, "height": HEIGHT,
            "source": {"author": AUTHOR, "license": "CC0 1.0", "url": SOURCE_URL,
                       "alt": "A dark vintage car parked beneath a tree on a residential street."},
            "steps": [{"name": title, "description": desc, "region": region}
                      for title, desc, region in STEPS],
        }
        (out / "steps.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        (work / "README.txt").write_text(
            "Motion Study source by Vladimir Kudinov, CC0 1.0.\n"
            + SOURCE_URL + "\n\n"
            + "Each step-N.json is an editable cumulative HelixLuma recipe.\n"
            + "Render with: python scripts/luma.py render step-7.json output.png --backend cpu\n",
            encoding="utf-8",
        )
        with zipfile.ZipFile(out / "motion-study.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(work.iterdir()):
                archive.write(file, file.name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: render.py OUTPUT_DIRECTORY")
    build(Path(sys.argv[1]))
