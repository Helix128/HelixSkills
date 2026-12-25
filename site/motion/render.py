#!/usr/bin/env python3
"""Render the Last Train still, inspection layers and portable recipes."""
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

SIZE = (1200, 800)
DEPTH_MODEL = "https://huggingface.co/onnx-community/depth-anything-v2-small/tree/4472b7362082ad9968fee890ca0f1e5aca36b93d"
SOURCE = {
    "author": "HelixSkills",
    "license": "Original generated still",
    "alt": "A weathered commuter train stands beside a rain-soaked platform.",
    "provenance": "Source still generated with OpenAI ImageGen. All shown edits were rendered locally with HelixLuma.",
}


def point(x, y):
    return [round(x * SIZE[0] / 1536), round(y * SIZE[1] / 1024)]


def polygon(*points):
    return {"shape": "polygon", "points": [point(*p) for p in points]}


def union(shapes):
    return {"combine": "union", "masks": shapes}


TRAIN_BOX = point(248, 216) + point(1391, 761)
TRAIN_CUE = polygon((294, 305), (415, 264), (621, 278), (1310, 460), (1367, 474),
                    (1367, 571), (702, 663), (350, 704), (294, 657))
GROUND_CUE = polygon((380, 747), (1070, 645), (1350, 604), (1360, 636), (900, 748))
STRIPE = polygon((268, 508), (650, 508), (879, 517), (1378, 526), (1378, 548),
                 (876, 556), (652, 565), (269, 560))
SEEDS = [point(*p) for p in [(289, 524), (553, 529), (720, 539), (769, 537), (785, 546), (943, 535), (1267, 532)]]
WINDOWS = [
    polygon((910, 407), (939, 413), (940, 441), (910, 436)),
    polygon((910, 443), (940, 449), (941, 496), (910, 492)),
    polygon((962, 416), (988, 422), (989, 447), (962, 443)),
    polygon((962, 450), (989, 454), (989, 497), (962, 494)),
    polygon((1006, 424), (1030, 429), (1030, 450), (1007, 446)),
    polygon((1007, 454), (1030, 458), (1031, 500), (1007, 497)),
    polygon((1046, 434), (1066, 438), (1066, 454), (1046, 452)),
    polygon((1046, 459), (1067, 462), (1067, 501), (1046, 499)),
    polygon((1084, 440), (1098, 443), (1098, 460), (1084, 458)),
    polygon((1084, 464), (1098, 466), (1098, 502), (1084, 501)),
    polygon((1113, 446), (1127, 448), (1127, 465), (1113, 463)),
    polygon((1113, 470), (1127, 470), (1128, 503), (1113, 503)),
    polygon((1145, 452), (1159, 456), (1159, 469), (1145, 467)),
    polygon((1145, 474), (1159, 475), (1159, 505), (1145, 504)),
]
LAMPS = [(312, 565, 16), (591, 567, 17)]
PLATFORM = polygon((0, 830), (1535, 590), (1535, 1023), (0, 1023))

SELECTIONS = {
    "selection-train.json": {
        "select": "grabcut", "source": "source.jpg", "bounds": TRAIN_BOX,
        "foreground": TRAIN_CUE, "background": GROUND_CUE, "feather": 1.6,
    },
    "selection-stripe.json": {
        "combine": "intersect", "masks": [
            {"select": "wand", "source": "source.jpg", "seeds": SEEDS, "tolerance": 37},
            STRIPE,
            "selection-train.png",
        ],
        "feather": 1,
    },
}

GRABCUT = {
    "label": "GrabCut + vector cues",
    "description": "A search box and two drawn cues isolate the train from the station.",
}
TRAIN_GUIDES = {"polygons": [
    [TRAIN_BOX[:2], [TRAIN_BOX[2], TRAIN_BOX[1]], TRAIN_BOX[2:], [TRAIN_BOX[0], TRAIN_BOX[3]]],
    TRAIN_CUE["points"], GROUND_CUE["points"],
]}
WAND = {
    "label": "Color wand + intersection",
    "description": "Seven seeds select connected blue paint. A vector band and the train mask clip the result.",
}


def stage(name, description, region, tools, selection=None, guides=None):
    details = dict(name=name, description=description, region=region, tools=tools)
    if selection:
        details["selection"] = selection
    if guides:
        details["guides"] = guides
    return details


STEPS = [
    stage("Original", "The station in flat afternoon light.", "Original still", []),
    stage("Dusk", "Lower the station into evening without losing the wet platform.",
          "Station and platform", ["Exposure −0.5 EV", "GrabCut", "Inverted mask"], GRABCUT, TRAIN_GUIDES),
    stage("Focus", "Soften distant details while the train stays sharp.",
          "Distant station and near pavement", ["Box blur · 3 px", "Depth Anything V2 Small", "Protected GrabCut silhouette"],
          {"label": "Relative depth + GrabCut",
           "description": "The depth map guides the focus falloff. A reviewed train mask keeps the body and its edges sharp."},
          {"image": "depth.webp"}),
    stage("Blue hour", "Shift the steel, sky and pavement toward the same cool evening light.",
          "Station and train", ["Color balance", "Blended coverage"]),
    stage("Oxblood stripe", "Shift the teal paint toward muted oxblood while retaining its wear.",
          "Connected pixels inside the paint stripe", ["Color wand · tolerance 37", "Vector limits", "Gradient map"],
          WAND, {"polygons": [STRIPE["points"]], "points": SEEDS}),
    stage("Windows", "Let a little warm light show through the side windows. The cab stays dark.",
          "Window glass", ["Vector panes", "Luminance mask", "Exposure +1.1 EV", "Color balance"],
          guides={"polygons": [window["points"] for window in WINDOWS]}),
    stage("Headlamps", "Switch on the headlamps and feather the light over their edges.",
          "Headlamps and nearby metal", ["Radial falloff", "Screen blend"]),
    stage("Wet stone", "Bring out the sky already reflecting in the wet pavement.",
          "Pavement highlights", ["Luminance intersection", "Vector clip", "Curves", "Color balance"],
          guides={"polygons": [PLATFORM["points"]]}),
    stage("Night print", "Lower the corners and bring out detail on the metal.",
          "Outer frame and train", ["Radial falloff", "Curves", "Selective sharpen"], GRABCUT, TRAIN_GUIDES),
]


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def mask_png(path, coverage):
    Image.fromarray(np.rint(np.clip(coverage, 0, 1) * 255).astype(np.uint8)).save(path, optimize=True)


def lamp_layer(work):
    yy, xx = np.mgrid[:SIZE[1], :SIZE[0]]
    glow = np.zeros_like(xx, dtype=np.float32)
    for x, y, radius in LAMPS:
        cx, cy = point(x, y)
        distance = np.hypot(xx - cx, yy - cy) / (radius * SIZE[0] / 1536)
        core = .78 * np.exp(-distance**2 / .105)
        lens = .34 * np.exp(-distance**2 / .38)
        halo = .06 * np.exp(-distance**2 / 1.3)
        glow = np.maximum(glow, np.where(distance < 2.1, core + lens + halo, 0))
    rgba = Image.new("RGBA", SIZE, (255, 224, 178, 255))
    rgba.putalpha(Image.fromarray(np.rint(np.clip(glow, 0, .90) * 255).astype(np.uint8)))
    rgba.save(work / "headlamps.png", optimize=True)
    return np.asarray(rgba.getchannel("A")) / 255


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="last-train-") as tmp:
        work = Path(tmp)
        for name in ("source.jpg", "selection-train.png", "depth.png"):
            shutil.copyfile(ROOT / name, work / name)
        for name, spec in SELECTIONS.items():
            write_json(work / name, {"size": list(SIZE), "mask": spec})
        train = np.rint(luma.coverage("selection-train.png", work, SIZE) * 255) / 255
        stripe = luma.coverage(SELECTIONS["selection-stripe.json"], work, SIZE)
        with Image.open(work / "source.jpg") as source:
            luminance = np.asarray(source.convert("L"), dtype=np.float32) / 255
            rgb = np.asarray(source, dtype=np.float32) / 255
        yy, xx = np.mgrid[:SIZE[1], :SIZE[0]]
        windows = luma.coverage({**union(WINDOWS), "feather": 1.5}, work, SIZE)
        windows *= np.clip((.40 - luminance) / .24, 0, 1)
        windows *= .88 - .25 * np.clip((yy - 320) / 75, 0, 1)
        platform = luma.coverage({**PLATFORM, "feather": 3}, work, SIZE)
        edge = np.clip((np.hypot((xx / SIZE[0] - .53) * 1.15, yy / SIZE[1] - .48) - .32) / .28, 0, 1)
        background = 1 - train
        train_guard = Image.fromarray(np.rint(train * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
        safe_background = 1 - np.asarray(train_guard, dtype=np.float32) / 255
        with Image.open(work / "depth.png") as depth_image:
            if depth_image.size != SIZE:
                raise ValueError("Depth map dimensions must match the source")
            depth_image.save(out / "depth.webp", "WEBP", lossless=True, method=4)
            depth = np.asarray(depth_image.convert("L"), dtype=np.float32)
        distant = np.clip((52 - depth) / 45, 0, 1)
        foreground = np.clip((depth - 125) / 125, 0, 1) * .40
        focus = safe_background * np.maximum(distant * (1 - platform * .62), foreground)
        sky_reflection = platform * np.clip((luminance - .38) / .25, 0, 1)
        # Protect the warm platform edge and other surfaces that do not reflect the sky.
        sky_reflection *= np.clip(1 - 5 * (rgb[..., 0] - rgb[..., 2]), 0, 1)
        blue_hour = np.clip((luminance - .06) / .19, 0, 1) * (.75 + background * .25)
        lamps = lamp_layer(work)
        masks = [background, focus, blue_hour, stripe, windows, lamps, sky_reflection,
                 np.maximum(edge * background, train * .7)]
        for index, coverage in enumerate(masks, 1):
            quantized = np.rint(coverage * 255)
            if not (np.any(quantized == 0) and np.any(quantized > 0)):
                raise ValueError(f"Step {index} needs protected and affected pixels")
            mask_png(work / f"mask-{index}.png", coverage)

        base = {"type": "image", "path": "source.jpg", "operations": []}
        headlamps = {"type": "image", "path": "headlamps.png", "blend": "screen"}
        operations = {
            1: [{"op": "exposure", "ev": -.5}],
            2: [{"op": "box_blur", "radius": 3}],
            3: [{"op": "color_balance", "red": -.012, "green": .003, "blue": .024}],
            4: [{"op": "gradient_map", "stops": [[0, "#210e14"], [.08, "#582830"],
                                                 [.29, "#a75c5e"], [1, "#e4a69f"]]}],
            5: [{"op": "exposure", "ev": 1.1}, {"op": "color_balance", "red": .063, "green": .034, "blue": .012}],
            7: [{"op": "curves", "points": [[0, 0], [.14, .15], [.40, .48], [.8, .84], [1, 1]]},
                {"op": "color_balance", "red": -.003, "green": .003, "blue": .012}],
        }
        overlays = []
        previous = None
        for index in range(len(STEPS)):
            if index in operations:
                base["operations"].extend({**op, "mask": f"mask-{index}.png"} for op in operations[index])
            if index == 6:
                overlays.append(headlamps)
            if index == 8:
                mask_png(work / "finish-edges.png", edge * background)
                mask_png(work / "finish-metal.png", train * .7)
                base["operations"].extend([
                    {"op": "curves", "points": [[0, 0], [.25, .205], [.7, .655], [1, 1]], "mask": "finish-edges.png"},
                    {"op": "sharpen", "radius": 2, "amount": .24, "mask": "finish-metal.png"},
                ])
            recipe = {"version": 1, "size": list(SIZE), "layers": [base, *overlays]}
            write_json(work / f"step-{index}.json", recipe)
            data, _ = luma.render(recipe, work, "cpu")
            photo = luma.png_image(data).convert("RGB")
            photo.save(out / f"photo-{index}.webp", "WEBP", lossless=True, method=4)
            with Image.open(out / f"photo-{index}.webp") as exported:
                current = np.asarray(exported.convert("RGB"))
            if index:
                with Image.open(work / f"mask-{index}.png") as mask:
                    coverage = np.asarray(mask)
                    mask.save(out / f"mask-{index}.webp", "WEBP", lossless=True, method=4)
                if np.array_equal(previous, current):
                    raise ValueError(f"Step {index} did not change the image")
                if not np.array_equal(previous[coverage == 0], current[coverage == 0]):
                    raise ValueError(f"Step {index} changed pixels outside its mask")
            previous = current

        write_json(out / "steps.json", {"width": SIZE[0], "height": SIZE[1], "source": SOURCE, "steps": STEPS})
        (work / "README.txt").write_text(
            "Last Train · Original station still generated with OpenAI ImageGen.\n"
            "All steps rendered locally with HelixLuma, using Pillow and NumPy.\n\n"
            "Render the finish with the installed HelixLuma CLI:\n"
            "  python scripts/luma.py render step-8.json final.png --backend cpu\n\n"
            "Regenerate the paint selection with the base dependencies:\n"
            "  python scripts/luma.py mask selection-stripe.json stripe.png\n"
            "Regenerate the train selection with optional OpenCV:\n"
            "  python scripts/luma.py mask selection-train.json train.png\n"
            "The render uses the bundled PNG masks, so OpenCV is only needed to regenerate GrabCut.\n"
            "Depth Anything V2 Small q8 supplied depth.png, with lighter pixels generally closer.\n"
            "The focus mask protects the reviewed train silhouette and tapers the rest by relative depth.\n"
            + DEPTH_MODEL + "\n"
            "Regenerate depth with optional scripts/depth.mjs, the source still and Transformers.js.\n",
            encoding="utf-8",
        )
        with zipfile.ZipFile(out / "motion-study.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(work.iterdir()):
                archive.write(file, file.name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: render.py OUTPUT_DIRECTORY")
    build(Path(sys.argv[1]))
