"""Executable coverage for deterministic visual review collection."""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageChops, ImageDraw
import numpy as np

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skills" / "helix-luma"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
import luma
import visual_review as review


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def output_digests(root):
    return {path.relative_to(root).as_posix(): file_sha(path)
            for path in sorted(root.rglob("*")) if path.is_file()}


def assert_complete_crop(case, outdir, source_path, artifact):
    """Require exact stage -> native box -> integer-scaled RGBA mappings."""
    actual_path = Path(outdir) / artifact["path"]
    with Image.open(actual_path) as produced:
        produced.load()
        case.assertEqual(produced.mode, "RGBA")
        case.assertEqual(list(produced.size), artifact["canvas_size"])
        produced = produced.copy()
    case.assertEqual(artifact["source_sha256"], file_sha(source_path))
    case.assertEqual(artifact["source_path"], source_path.name)
    case.assertEqual(artifact["coordinate_space"], "oriented native stage pixels [left,top,right,bottom]")
    box = artifact["crop_box"]
    scale = artifact["zoom_integer"]
    case.assertIsInstance(scale, int)
    case.assertGreaterEqual(scale, 1)
    width, height = box[2] - box[0], box[3] - box[1]
    expected_body = [width * scale, height * scale]
    case.assertEqual(artifact["body_size"], expected_body)
    body_y = artifact["header_height"]
    case.assertGreaterEqual(body_y, 52)
    footer_height = artifact["canvas_size"][1] - body_y - expected_body[1]
    assert_footer_fits(case, produced, artifact, body_y)
    case.assertEqual(artifact["body_padding"], [16, body_y, 16, footer_height])
    case.assertEqual(artifact["body_position"], [16, body_y])
    case.assertEqual(artifact["body_range"], {"x": [16, 16 + expected_body[0]], "y": [body_y, body_y + expected_body[1]]})
    case.assertEqual(artifact["visible_source_span"], [width, height])
    case.assertEqual(artifact["visible_source_pixel_count"], width * height)
    case.assertTrue(artifact["region_complete"])
    case.assertEqual(artifact["lost_columns"], 0)
    expected = luma.png_image(luma.load(source_path)).convert("RGBA").crop(tuple(box))
    scaled = expected.resize(tuple(expected_body), Image.Resampling.NEAREST)
    case.assertIsNone(ImageChops.difference(produced.crop((16, body_y, 16 + expected_body[0], body_y + expected_body[1])), scaled).getbbox())
    # Explicitly check the first/last pixel of scaled blocks, not only region presence.
    for source_x, source_y in ((0, 0), (width - 1, height - 1), (width // 2, height // 2)):
        expected_pixel = expected.getpixel((source_x, source_y))
        for dx, dy in ((0, 0), (scale - 1, 0), (0, scale - 1), (scale - 1, scale - 1)):
            case.assertEqual(produced.getpixel((16 + source_x * scale + dx, body_y + source_y * scale + dy)), expected_pixel)
    np.testing.assert_array_equal(np.asarray(produced)[body_y:body_y + expected_body[1], 16:16 + expected_body[0], 3],
                                  np.asarray(scaled)[..., 3])


def assert_footer_fits(case, image, artifact, body_y):
    """Independent Pillow glyph bounds for the preserved footer, including descenders."""
    footer = "Stored reference is separate evidence; current/previous stage pixels above are freshly loaded and complete."
    draw = ImageDraw.Draw(image)
    font = review._font(10)
    lines = review._wrap(draw, footer, font, image.width - 16)
    text_y = body_y + artifact["body_size"][1] + 4
    boxes = [draw.textbbox((8, text_y + index * 22), line, font=font)
             for index, line in enumerate(lines)]
    case.assertTrue(all(box[0] >= 0 and box[1] >= body_y + artifact["body_size"][1]
                        and box[2] <= image.width and box[3] <= image.height for box in boxes),
                    f"footer glyphs escaped canvas: boxes={boxes}, canvas={image.size}")
    case.assertEqual(artifact["footer_height"], image.height - (body_y + artifact["body_size"][1]))
    case.assertEqual(artifact["footer_text"], footer)
    case.assertEqual(len(artifact["footer_line_boxes"]), len(lines))


def source_digests(root):
    return {path.relative_to(root).as_posix(): file_sha(path)
            for path in sorted(root.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}


class TemporaryFixture:
    """Create a real, editable fixture outside the repository."""

    def __init__(self, root):
        self.root = Path(root) / "fixtures with spaces"
        self.family = self.root / "optics"
        self.case = self.family / "OPT-01"
        self.case.mkdir(parents=True)
        generator = self.family / "generate.py"
        # Test custom fixture roots without re-certifying an unrelated local clone.
        # The canonical installed-family generator is copied but never executed here.
        shutil.copy2(SKILL / "examples" / "flagship" / "optics" / "generate.py", generator)
        for name, color in (("input.png", (42, 80, 130, 255)),
                            ("previous.png", (40, 82, 130, 255))):
            image = Image.new("RGBA", (8, 6), color)
            image.putpixel((3, 3), (250, 123, 77, 0))
            image.putpixel((4, 4), (34, 155, 187, 128))
            image.save(self.case / name, icc_profile=luma.SRGB)
        recipe = {"version": 1, "size": [8, 6], "layers": [{
            "type": "image", "path": "input.png", "operations": [{
                "op": "flagship.optics.bloom", "version": 1, "sigma": 0,
                "amount": 0.3, "threshold": 0, "source_chroma": 0.75,
            }],
        }]}
        (self.case / "recipe.json").write_text(json.dumps(recipe), encoding="utf-8")
        previous_recipe = copy.deepcopy(recipe)
        previous_recipe["layers"][0]["operations"] = []
        (self.case / "previous-recipe.json").write_text(json.dumps(previous_recipe), encoding="utf-8")
        luma.main(["render", str(self.case / "recipe.json"), str(self.case / "output.png"), "--backend", "cpu"])
        baseline_recipe = copy.deepcopy(recipe)
        baseline_recipe["layers"][0]["operations"][0]["sigma"] = 0.5
        (self.case / "baseline-recipe.json").write_text(json.dumps(baseline_recipe), encoding="utf-8")
        luma.main(["render", str(self.case / "baseline-recipe.json"), str(self.case / "baseline.png"), "--backend", "cpu"])
        for name, source in (("contact-sheet.png", "previous.png"), ("mask-overlay.png", "input.png")):
            (self.case / "review").mkdir(exist_ok=True)
            image = Image.open(self.case / source)
            image.save(self.case / "review" / name)
        for name, source in (("critical-center.png", "previous.png"), ("critical-alias.png", "output.png")):
            with Image.open(self.case / source) as image:
                image.crop((1, 1, 5, 5)).resize((280, 280), Image.Resampling.NEAREST).save(self.case / "review" / name)
        self.manifest = {
            "schema_version": 1, "id": "OPT-01", "family": "optics",
            "title": "Temporary legible source/baseline pair",
            "origin": {"kind": "original-procedural", "creator": "Test author",
                       "description": "authored temporary optical pixels", "source_url": None},
            "license_permission": {"spdx": "CC0-1.0", "permission": "generator header dedication",
                                   "evidence": "generate.py license header"},
            "attribution": "Test author — Temporary pixels (CC0-1.0)",
            "generator": {"entry": "generate.py", "variant": "OPT-01",
                          "command": "python -B generate.py --fixture OPT-01",
                          "dependencies": ["Pillow>=10.1", "numpy>=1.24"],
                          "algorithm_version": 1, "sha256": file_sha(generator)},
            "seed": 101, "input": "input.png", "input_sha256": file_sha(self.case / "input.png"),
            "source_sha256": {"input.png": file_sha(self.case / "input.png")},
            "previous": "previous.png", "recipe": "recipe.json", "output": "output.png",
            "alternatives": [{
                "id": "OPT-01-sampled-baseline", "input": "input.png", "previous": "previous.png",
                "recipe": "baseline-recipe.json", "output": "baseline.png", "alternative_branch": True,
                "expected": {"size": [8, 6], "sha256": file_sha(self.case / "baseline.png"),
                             "numeric": ["temporary-real-recipe"], "visual_evidence": ["reuse requires direct view_image"]},
                "review": {"status": "unreviewed", "reviewer": None, "date": None, "notes": None},
            }],
            "runtime": {"python": sys.version.split()[0], "pillow": "test", "numpy": np.__version__, "platform": "test"},
            "expected": {"size": [8, 6], "sha256": file_sha(self.case / "output.png"),
                         "numeric": ["temporary-real-recipe"], "visual_evidence": ["source is distinct from sampled baseline"]},
            "evidence": {"contact_sheet": "review/contact-sheet.png",
                         "native_crops": ["review/critical-center.png", "review/critical-alias.png"],
                         "crop_boxes_native": {"review/critical-center.png": [1, 1, 5, 5],
                                               "review/critical-alias.png": [0, 0, 4, 4]},
                         "mask_overlay": "review/mask-overlay.png", "previous_recipe": "previous-recipe.json"},
            "review": {"status": "unreviewed", "reviewer": None, "date": None, "notes": None},
        }
        self.save()

    def save(self):
        (self.case / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")

    def build(self, scratch, render=False):
        return review.build(fixtures_root=self.root, outdir=Path(scratch) / "result with spaces",
                            families=["optics"], cases=["OPT-01"], render=render)


class AdversarialFixture:
    """A real BOK-02 fixture plus trusted shared generator in temporary storage."""

    def __init__(self, root):
        self.root = Path(root)
        self.family = self.root / "fixtures with spaces" / "bokeh"
        self.case = self.family / "BOK-02"
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "fixtures with spaces").mkdir(exist_ok=True)
        self.family.mkdir(exist_ok=True)
        original = SKILL / "examples/flagship/bokeh"
        shutil.copytree(original / "BOK-02", self.case)
        shutil.copy2(original / "generate.py", self.family / "generate.py")
        self.manifest_path = self.case / "manifest.json"
        self.manifest = json.loads(self.manifest_path.read_text())

    def save(self):
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        # Establish the post-mutation source snapshot for every CLI helper,
        # including direct/subprocess invocations that bypass fixture.cli().
        self.before = source_digests(self.root / "fixtures with spaces")

    def cli(self, script=None, no_render=True):
        output = self.root / "output with spaces"
        argv = [sys.executable, "-B", str(script or SCRIPTS / "visual_review.py"),
                "--fixtures", str(self.root / "fixtures with spaces"),
                "--outdir", str(output), "--family", "bokeh", "--case", "BOK-02"]
        if no_render:
            argv.append("--no-render")
        before = source_digests(self.root / "fixtures with spaces")
        completed = subprocess.run(argv, capture_output=True, text=True, timeout=180)
        self.completed = completed
        self.output = output
        self.before = before
        return completed

    def assert_unchanged(self, case):
        case.assertEqual(source_digests(self.root / "fixtures with spaces"), self.before)


class TemporaryContractTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="luma visual review ")
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_temporary_reproducible_sheets_reject_reuse_and_preserve_sources(self):
        fixture = TemporaryFixture(self.root)
        before = source_digests(fixture.root)
        first = fixture.build(self.root / "one", render=True)
        second = fixture.build(self.root / "two", render=True)
        self.assertTrue(first["valid"], first["failing_checks"])
        self.assertTrue(first["complete_evidence"])
        self.assertEqual(first, second)
        self.assertEqual(output_digests(self.root / "one/result with spaces"),
                         output_digests(self.root / "two/result with spaces"))
        self.assertEqual(before, source_digests(fixture.root))
        case = first["families"][0]
        self.assertEqual(case["fresh_primary_cpu_render"]["status"], "pass")
        self.assertTrue(case["fresh_primary_cpu_render"]["bytes_exact_with_stored_reference"])
        self.assertTrue(any(item["name"] == "fresh_render.repeat" and item["status"] == "pass"
                            for item in case["checks"]))
        with Image.open(self.root / "one/result with spaces/sheets/optics/OPT-01.png") as sheet:
            self.assertGreater(sheet.width, 1000)
        for artifact in first["artifacts"]:
            if artifact["kind"] == "native-crop":
                self.assertIn("zoom", artifact["path"])
                source_name = "previous.png" if artifact["source_stage"] == "previous" else "output.png"
                assert_complete_crop(self, self.root / "one/result with spaces",
                                     fixture.case / source_name, artifact)
        # Source image is never displayed as a baseline or as an effect output.
        sheet = next(item for item in case["checks"] if item["name"] == "output.sha256")
        self.assertEqual(sheet["status"], "pass")
        self.assertEqual(case["alternatives_and_controls"][0]["kind"], "baseline-alias-control")
        reused = self.root / "one" / "result with spaces"
        completed = subprocess.run([sys.executable, "-B", str(SCRIPTS / "visual_review.py"),
                                    "--fixtures", str(fixture.root), "--outdir", str(reused),
                                    "--family", "optics", "--case", "OPT-01"], capture_output=True, text=True)
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("nonempty", completed.stderr)
        self.assertEqual(before, source_digests(fixture.root))

    def test_complete_wrapped_footer_and_descenders_fit_eight_regressions(self):
        declarations = [("color", "COL-02", 0), ("color", "COL-03", 1),
                        ("bokeh", "BOK-01", 0), ("bokeh", "BOK-02", 2),
                        ("bokeh", "BOK-03", 2), ("bokeh", "BOK-03", 3),
                        ("print", "PRI-01", 2), ("print", "PRI-03", 1)]
        root = self.root / "footer cases"
        root.mkdir()
        for family, name, index in declarations:
            base = SKILL / "examples" / "flagship" / family / name
            manifest = json.loads((base / "manifest.json").read_text())
            reference, box = list(manifest["evidence"]["crop_boxes_native"].items())[index]
            for role, stage in (("previous", manifest["previous"]), ("current", manifest["output"])):
                image, artifact = review._make_review_crop(base / stage, box, name, role, reference)
                self.assertGreaterEqual(len(artifact["footer_line_boxes"]), 2, name)
                path = root / (family + "-" + name + "-" + role + ".png")
                image.save(path)
                assert_complete_crop(self, root, base / stage, artifact | {"path": path.name})

    def test_zero_content_or_long_footer_uses_measured_bounds_without_body_changes(self):
        root = self.root / "footer metrics"
        root.mkdir()
        source = root / "input.png"
        image = Image.new("RGBA", (98, 310))
        for y in range(image.height):
            image.putpixel((0, y), (255, 0, 0, y % 256))
            image.putpixel((image.width - 1, y), (0, 255, 0, (y + 128) % 256))
        image.save(source, icc_profile=luma.SRGB)
        for box, case in (([0, 0, 1, 1], "x"), ([0, 309, 31, 310], "long-region-ᚠġgg"),
                          ([0, 0, 98, 310], "g"), ([0, 0, 98, 1], "wide-glyph-y")):
            image, artifact = review._make_review_crop(source, box, case, "current", "glyph-probe")
            path = root / ("-".join(map(str, box)) + ".png")
            image.save(path)
            assert_complete_crop(self, root, source, artifact | {"path": path.name})
            draw = ImageDraw.Draw(image)
            font = review._font(10)
            last = len(artifact["footer_line_boxes"]) - 1
            y = artifact["header_height"] + artifact["body_size"][1] + 4 + 22 * last
            descender = draw.textbbox((8, y), "Agjypqgg", font=font)
            self.assertGreater(descender[3], descender[1])
            self.assertLessEqual(descender[3], image.height)
        probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        font = review._font(10)
        for empty in ("", "   ", "\n"):
            self.assertEqual(review._wrapped_text_bounds(probe, (8, 0), empty, 1, font)["ink_bounds"], None)
        long_text = "tiny-case-long-glyph " + "Agjypqgg" * 100
        metrics = review._wrapped_text_bounds(probe, (8, 0), long_text, 34, font)
        self.assertGreater(metrics["ink_bounds"][3], 22)
        self.assertEqual(metrics["ink_bounds"], draw_bounds := review._wrapped_text_bounds(ImageDraw.Draw(image), (8, 0), long_text, 34, font)["ink_bounds"])
        self.assertGreaterEqual(metrics["reserved_bottom"], draw_bounds[3])

    def test_wide_high_narrow_and_partial_alpha_crops_map_every_pixel(self):
        root = self.root / "pixel evidence"
        root.mkdir()
        source = root / "previous.png"
        image = Image.new("RGBA", (240, 425), (20, 40, 60, 255))
        for x, y, rgba in ((0, 0, (1, 2, 3, 0)),
                           (239, 424, (250, 240, 210, 255)),
                           (100, 123, (33, 170, 88, 128)),
                           (0, 415, (90, 15, 200, 64)),
                           (4, 424, (200, 11, 8, 0))):
            image.putpixel((x, y), rgba)
        image.save(source, icc_profile=luma.SRGB)
        boxes = ([8, 4, 226, 31], [3, 0, 4, 425], [0, 0, 1, 1], [0, 415, 6, 425], [90, 115, 110, 133])
        seen_alpha = set()
        for box in boxes:
            zoom, metadata = review._make_review_crop(source, box, "PIXEL-PROBE",
                                                      "previous", "declared-synthetic-box")
            path = root / ("-".join(map(str, box)) + ".png")
            zoom.save(path)
            self.assertNotIn(".", str(metadata["zoom_integer"]))
            assert_complete_crop(self, root, source, metadata | {"path": path.name})
            region = metadata["crop_box"]
            expected = luma.png_image(luma.load(source)).convert("RGBA").crop(region)
            seen_alpha.update(int(value) for value in np.unique(np.asarray(expected)[..., 3]))
            self.assertEqual(metadata["source_stage"], "previous")
            self.assertEqual(metadata["stored_reference"], "declared-synthetic-box")
        self.assertIn(0, seen_alpha)
        self.assertIn(64, seen_alpha)
        self.assertIn(128, seen_alpha)
        self.assertIn(255, seen_alpha)
        check_root = self.root / "alpha-BOK03"
        check_root.mkdir()
        shutil.copy2(SKILL / "examples/flagship/bokeh/BOK-03/cutout.png", check_root / "cutout.png")
        original = Path(SKILL / "examples/flagship/bokeh/BOK-03/cutout.png")
        for box, reference in (([0, 89, 43, 128], "review/critical-hidden-control.png"),
                               ([20, 20, 68, 70], "synthetic-transparent-window")):
            cropped, record = review._make_review_crop(original, box, "BOK-03", "current", reference)
            path = root / ("rgba-" + str(box[0]) + ".png")
            cropped.save(path)
            assert_complete_crop(self, root, original, record | {"path": path.name})
            alpha = set(np.unique(np.asarray(cropped)[record["header_height"]:record["header_height"] + record["body_size"][1], 16:16 + record["body_size"][0], 3]).tolist())
            self.assertTrue(any(value < 255 for value in alpha))

    def test_missing_metadata_source_and_incompatible_license_fail_precisely(self):
        cases = (("license_permission", "license.permission"),
                 ("attribution", "schema.attribution"),
                 ("origin", "origin.kind"))
        for index, (field, failure) in enumerate(cases):
            with self.subTest(field=field):
                fixture = TemporaryFixture(self.root / str(index))
                fixture.manifest.pop(field)
                fixture.save()
                with self.assertRaisesRegex(review.ReviewError, field):
                    fixture.build(self.root / str(index))
        fixture = TemporaryFixture(self.root / "foreign")
        fixture.manifest["origin"]["kind"] = "external-stock"
        fixture.manifest["license_permission"]["spdx"] = "UNLICENSED"
        fixture.save()
        result = fixture.build(self.root / "foreign")
        self.assertFalse(result["valid"])
        self.assertTrue(any("origin.kind" in item for item in result["failing_checks"]))
        self.assertTrue(any("license.permission" in item for item in result["failing_checks"]))
        self.assertEqual(result["counts"]["excluded"], 1)
        self.assertIs(result["excluded"][0]["images_exported"], False)
        self.assertFalse((self.root / "foreign/result with spaces/sheets/optics/OPT-01.png").exists())
        self.assertIsNone(result["families"][0]["new_contact_sheet"])

    def test_corrupted_reference_and_bad_hashes_are_not_missing_file_success(self):
        fixture = TemporaryFixture(self.root / "bad-hash")
        fixture.manifest["expected"]["sha256"] = "0" * 64
        fixture.save()
        result = fixture.build(self.root / "bad-hash")
        self.assertFalse(result["valid"])
        self.assertTrue(any("output.sha256" in item and "actual" in item for item in result["failing_checks"]))
        fixture = TemporaryFixture(self.root / "corrupt")
        (fixture.case / "output.png").write_bytes(b"corrupt but present PNG")
        result = fixture.build(self.root / "corrupt")
        self.assertFalse(result["valid"])
        self.assertTrue(any("output.decodes" in item and "undecodable" in item for item in result["failing_checks"]))
        self.assertTrue(any("output.sha256" in item for item in result["failing_checks"]))
        cli_output = self.root / "corrupt-cli/result with spaces"
        completed = subprocess.run([sys.executable, "-B", str(SCRIPTS / "visual_review.py"),
                                    "--fixtures", str(fixture.root), "--outdir", str(cli_output),
                                    "--family", "optics", "--case", "OPT-01"],
                                   capture_output=True, text=True, timeout=120)
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertTrue(any("output.decodes" in item for item in json.loads(completed.stdout)["failing_checks"]))
        fixture = TemporaryFixture(self.root / "missing")
        (fixture.case / "output.png").unlink()
        result = fixture.build(self.root / "missing")
        self.assertFalse(result["valid"])
        self.assertTrue(any("output.exists" in item for item in result["failing_checks"]))

    def test_generator_seed_and_traversal_never_get_silently_accepted(self):
        fixture = TemporaryFixture(self.root / "seed")
        del fixture.manifest["seed"]
        fixture.save()
        with self.assertRaises(review.ReviewError):
            fixture.build(self.root / "seed")
        fixture = TemporaryFixture(self.root / "unsafe")
        fixture.manifest["input"] = "../escape.png"
        fixture.save()
        with self.assertRaises(review.ReviewError):
            fixture.build(self.root / "unsafe")
        self.assertFalse((self.root / "escape.png").exists())

    def test_crop_coordinates_are_observed_never_invented(self):
        fixture = TemporaryFixture(self.root / "missing-boxes")
        del fixture.manifest["evidence"]["crop_boxes_native"]
        fixture.save()
        result = fixture.build(self.root / "missing-boxes")
        self.assertTrue(result["valid"], result["failing_checks"])
        unavailable_boxes = [item for item in result["unavailable"] if "crop_coordinates" in item]
        self.assertEqual(len(unavailable_boxes), 2)
        self.assertTrue(all("no coordinates invented" in item for item in unavailable_boxes))
        self.assertFalse(result["complete_evidence"])
        for index, bad_box in enumerate(([-1, 0, 4, 4], [1, 1, 1, 4], [1, 1, 4, 1], [99, 0, 101, 2])):
            fixture = TemporaryFixture(self.root / f"bad-box-{index}")
            fixture.manifest["evidence"]["crop_boxes_native"]["review/critical-alias.png"] = bad_box
            fixture.save()
            before = source_digests(fixture.root)
            destination = fixture.root.parent / f"closed destination {index}"
            completed = subprocess.run([sys.executable, "-B", str(SCRIPTS / "visual_review.py"),
                                        "--fixtures", str(fixture.root), "--outdir", str(destination),
                                        "--family", "optics", "--case", "OPT-01"], capture_output=True, text=True)
            self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
            self.assertTrue(any(term in completed.stderr for term in ("negative/empty", "exceeds oriented", "crop_boxes_native", "native crop box")))
            self.assertEqual(list(destination.iterdir()), [], completed.stderr)
            self.assertEqual(before, source_digests(fixture.root))
        unrelated = self.root / "existing sentinel.png"
        unrelated.write_bytes(b"do not overwrite")
        with self.assertRaises(review.ReviewError):
            review.build(fixtures_root=fixture.root, outdir=unrelated, families=["optics"], cases=["OPT-01"])
        self.assertEqual(unrelated.read_bytes(), b"do not overwrite")

    def test_source_copy_with_spaces_is_executable_and_fail_closed(self):
        package = self.root / "installed skill with spaces"
        shutil.copytree(SKILL, package, ignore=shutil.ignore_patterns("__pycache__"))
        output = self.root / "safe output with spaces"
        command = [sys.executable, "-B", str(package / "scripts" / "visual_review.py"),
                   "--outdir", str(output), "--self-test"]
        first = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(json.loads(first.stdout)["unsafe_paths_rejected"], 3)
        reuse = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(reuse.returncode, 2)
        self.assertIn("nonempty", reuse.stderr)
        missing = subprocess.run([sys.executable, "-B", str(package / "scripts" / "visual_review.py"),
                                  "--fixtures", str(self.root / "does not exist"),
                                  "--outdir", str(self.root / "missing-output")], capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("missing integrated family", missing.stderr)


class RealInventoryTest(unittest.TestCase):
    def test_all_24_real_inventory_links_params_and_runtime_contracts(self):
        with tempfile.TemporaryDirectory(prefix="luma all real visual ") as scratch:
            before = source_digests(SKILL)
            report = review.build(fixtures_root=SKILL / "examples" / "flagship",
                                  outdir=Path(scratch) / "all cases", render=False)
            self.assertTrue(report["valid"], report["failing_checks"])
            self.assertEqual(report["counts"]["families"], 8)
            self.assertEqual(report["counts"]["cases"], 24)
            self.assertTrue(all(count >= 3 for count in report["counts"]["by_family"].values()))
            self.assertEqual(len(report["operation_contracts"]), 17)
            self.assertTrue(report["runtime_enforcement"]["valid"], report["runtime_enforcement"]["failing_checks"])
            by_id = {case["case"]: case for case in report["families"]}
            self.assertEqual(set(by_id), {f"{prefix}-{index:02d}"
                                          for prefix in ("OPT", "COL", "BOK", "GRA", "PRI", "REL", "STY", "PRO")
                                          for index in range(1, 4)})
            for case in by_id.values():
                self.assertTrue(case["provenance"]["origin"]["kind"])
                self.assertEqual(case["provenance"]["license_permission"]["spdx"], "CC0-1.0")
                self.assertIsNotNone(case["provenance"]["generator"]["sha256"])
                self.assertIsInstance(case["provenance"]["seed"], int)
                self.assertTrue(case["effect_parameters"])
                self.assertFalse(case["review"]["image_inspection"])
                self.assertTrue(any(item["name"] == "fresh_render.disabled" and item["status"] == "unavailable"
                                    for item in case["checks"]))
                for link in case["linked_paths"]:
                    base = Path(scratch) / "all cases" if link["path_base"] == "generated" else SKILL / "examples" / "flagship" / case["family"] / case["case"]
                    self.assertTrue((base / link["path"]).resolve().is_file(), link)
                    if link["role"] == "generator":
                        self.assertEqual(link["path"], "../generate.py")
            bok = by_id["BOK-01"]
            self.assertTrue(any(item["id"] == "BOK-01-sampled-baseline" for item in bok["alternatives_and_controls"]))
            self.assertTrue(any("quadratic" in param for param in bok["effect_parameters"]))
            self.assertTrue(any("#ff6030" in param for param in by_id["OPT-01"]["effect_parameters"]))
            self.assertGreaterEqual(by_id["COL-03"]["counts"]["sheet_tiles"], 4)
            self.assertEqual(report["counts"]["native_crop_pngs"], 80)
            self.assertEqual(report["counts"]["declared_native_crop_regions"], 40)
            crop_artifacts = [item for item in report["artifacts"] if item["kind"] == "native-crop"]
            self.assertEqual(len(crop_artifacts), 80)
            largest = 0
            for artifact in crop_artifacts:
                original = json.loads((SKILL / "examples/flagship" / artifact["family"] / artifact["case"] / "manifest.json").read_text())
                artifact_box = original["evidence"]["crop_boxes_native"][artifact["stored_reference"]]
                self.assertEqual(artifact["crop_box"], artifact_box)
                stage_field = "output" if artifact["source_stage"] == "current" else "previous"
                source = SKILL / "examples/flagship" / artifact["family"] / artifact["case"] / original[stage_field]
                assert_complete_crop(self, Path(scratch) / "all cases", source, artifact)
                largest = max(largest, artifact["body_size"][0])
            self.assertGreaterEqual(largest, 1744)  # The previous 320px viewport lost 81.65% of this region.
            for case_id in ("GRA-01", "GRA-02", "GRA-03"):
                self.assertEqual(by_id[case_id]["provenance"]["original_review"]["status"], "unreviewed")
            self.assertEqual(before, source_digests(SKILL))

    def test_complete_installed_cli_twice_is_byte_reproducible(self):
        with tempfile.TemporaryDirectory(prefix="luma installed visual ") as scratch:
            root = Path(scratch)
            package = root / "installed source copy with spaces"
            shutil.copytree(SKILL, package, ignore=shutil.ignore_patterns("__pycache__"))
            executable = package / "scripts" / "visual_review.py"
            cli = [sys.executable, "-B", str(executable), "--outdir"]
            results = []
            for iteration in range(2):
                output = root / f"positive run {iteration} with spaces"
                completed = subprocess.run([*cli, str(output)], cwd=root, capture_output=True, text=True, timeout=300)
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                stdout = json.loads(completed.stdout)
                self.assertEqual(stdout["counts"]["cases"], 24)
                results.append(output_digests(output))
            self.assertEqual(results[0], results[1])
            manifest = json.loads((root / "positive run 0 with spaces" / "manifest.json").read_text())
            self.assertTrue(manifest["valid"], manifest["failing_checks"])
            self.assertFalse(manifest["visual_inspection_complete"])
            self.assertGreater(len(manifest["unavailable"]), 0)
            self.assertTrue(all(case["fresh_primary_cpu_render"]["bytes_exact_with_stored_reference"]
                               for case in manifest["families"]))
            for item in manifest["artifacts"]:
                self.assertFalse(Path(item["path"]).is_absolute())
                self.assertEqual(file_sha(root / "positive run 0 with spaces" / item["path"]), item["sha256"])
            self.assertEqual(manifest["counts"]["native_crop_pngs"], 80)
            self.assertEqual(manifest["counts"]["declared_native_crop_regions"], 40)
            for case in manifest["families"]:
                self.assertTrue(case["fresh_primary_cpu_render"]["repeat_pixel_arrays_exact"])
                self.assertTrue(case["fresh_primary_cpu_render"]["repeat_png_bytes_exact"])
            for item in manifest["artifacts"]:
                if item["kind"] == "native-crop" and item["case"] == "PRI-01" and item["stored_reference"] == "review/critical-wedge.png":
                    self.assertEqual(item["body_size"], [218 * 8, 27 * 8])
                    self.assertEqual(item["canvas_size"], [218 * 8 + 32, 27 * 8 + item["header_height"] + item["footer_height"]])
                if item["kind"] == "native-crop" and item["case"] == "BOK-01" and item["stored_reference"] == "review/critical-ramp-line.png":
                    self.assertEqual(item["body_size"], [161 * 8, 42 * 8])
                    self.assertEqual(item["canvas_size"], [161 * 8 + 32, 42 * 8 + item["header_height"] + item["footer_height"]])


class AdversarialInventoryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="t408 adversarial ")
        self.scratch = Path(self.temp.name)
        self.script = self.scratch / "installed luma with spaces"
        shutil.copytree(SKILL, self.script, ignore=shutil.ignore_patterns("__pycache__"))

    def tearDown(self):
        self.temp.cleanup()

    def fixture(self, name):
        return AdversarialFixture(self.scratch / name)

    def assert_bad(self, name, mutate, expected_text):
        fixture = self.fixture(name)
        mutate(fixture)
        fixture.save()
        completed = fixture.cli(script=self.script / "scripts/visual_review.py")
        self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
        self.assertIn(expected_text, completed.stdout + completed.stderr)
        self.assertNotIn("Traceback (most recent call last)", completed.stderr)
        self.assertEqual(list(fixture.output.rglob("*")), [])
        fixture.assert_unchanged(self)

    def test_malformed_nested_metadata_never_leaks_tracebacks(self):
        cases = [
            ("origin-list", lambda f: f.manifest.__setitem__("origin", []), "origin"),
            ("expected-list", lambda f: f.manifest.__setitem__("expected", []), "expected"),
            ("dimension-list", lambda f: f.manifest.__setitem__("auxiliary_inputs", {"depth": {"path": "depth.png", "sha256": f.manifest["source_sha256"]["depth.png"], "dimensions": []}}), "dimensions"),
            ("protection-list", lambda f: f.manifest.__setitem__("protection", []), "protection"),
            ("source-sha-list", lambda f: f.manifest.__setitem__("source_sha256", []), "source_sha256"),
            ("auxiliary-list", lambda f: f.manifest.__setitem__("auxiliary_inputs", []), "auxiliary_inputs"),
        ]
        for name, mutation, text in cases:
            with self.subTest(name=name):
                self.assert_bad(name, mutation, text)

    def test_missing_paths_bad_types_and_invalid_json_exit_two(self):
        for field in ("input", "previous", "recipe", "output"):
            with self.subTest(field="missing-" + field):
                self.assert_bad("missing-" + field, lambda f, name=field: f.manifest.pop(name), field)
            with self.subTest(field="bad-type-" + field):
                self.assert_bad("bad-type-" + field, lambda f, name=field: f.manifest.__setitem__(name, [name + ".png"]), field)
        self.assert_bad("invalid-recipe-json", lambda f: (f.case / "recipe.json").write_text("{", encoding="utf-8"), "recipe.json")

    def test_required_hashes_and_trusted_generator(self):
        self.assert_bad("missing-generator-hash", lambda f: f.manifest["generator"].pop("sha256"), "generator.sha256")
        self.assert_bad("missing-expected-hash", lambda f: f.manifest["expected"].pop("sha256"), "expected.sha256")
        def missing_input(f):
            f.manifest.pop("input_sha256")
            f.manifest["source_sha256"].pop(f.manifest["input"])
        self.assert_bad("missing-input-hash", missing_input, "input_sha256")
        self.assert_bad("empty-output-hash", lambda f: f.manifest["expected"].__setitem__("sha256", ""), "expected.sha256")
        self.assert_bad("generator-subdir", lambda f: f.manifest["generator"].__setitem__("entry", "sub/generate.py"), "generator.entry")
        self.assert_bad("generator-escape", lambda f: f.manifest["generator"].__setitem__("entry", "../../generate.py"), "generator.entry")
        fixture = self.fixture("real-local-fake-ignored")
        original = (SKILL / "examples/flagship/bokeh/generate.py").read_text()
        (fixture.case / "generate.py").write_text(original.replace("CC0-1.0", "NOT-A-LICENSE"), encoding="utf-8")
        fixture.save()
        completed = fixture.cli(script=self.script / "scripts/visual_review.py")
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads((fixture.output / "manifest.json").read_text())
        generators = [item for case in report["families"] for item in case["linked_paths"] if item["role"] == "generator"]
        self.assertEqual(generators[0]["path"], "../generate.py")
        self.assertEqual(file_sha(fixture.family / "generate.py"), report["families"][0]["provenance"]["generator"]["sha256"])
        fixture.assert_unchanged(self)

    def test_edited_and_baseline_substitution_rejected(self):
        self.assert_bad("edited-is-input", lambda f: f.manifest["evidence"].__setitem__("edited_output", "input.png"), "duplicates another stage")
        self.assert_bad("edited-is-baseline", lambda f: f.manifest["evidence"].__setitem__("edited_output", "baseline.png"), "duplicates another stage")
        def branch_false(f):
            f.manifest["alternatives"][0]["alternative_branch"] = False
        self.assert_bad("branch-false-baseline", branch_false, "alternative_branch")
        def baseline_input(f):
            f.manifest["alternatives"][0].update(alternative_branch=False, input="baseline.png")
        self.assert_bad("baseline-as-input", baseline_input, "baseline")
        def recipe_substitution(f):
            recipe = json.loads((f.case / "recipe.json").read_text())
            recipe["layers"][0]["path"] = "baseline.png"
            (f.case / "recipe.json").write_text(json.dumps(recipe))
        self.assert_bad("recipe-source-substitution", recipe_substitution, "effect source")

    def test_outdir_and_parent_symlinks_and_inside_inventory(self):
        fixture = self.fixture("output-safety")
        fixture.save()
        fixture.before = source_digests(fixture.root / "fixtures with spaces")
        legitimate = self.scratch / "external untouched artifact"
        legitimate.mkdir()
        sentinel = legitimate / "retain.bin"
        sentinel.write_bytes(b"do-not-touch")
        stem = {
            "outdir-link": self.scratch / "outdir-link",
            "parent-link": self.scratch / "parent-link",
        }
        stem["outdir-link"].symlink_to(legitimate, target_is_directory=True)
        stem["parent-link"].symlink_to(legitimate, target_is_directory=True)
        for name, destination in (("direct", stem["outdir-link"]),
                                  ("parent", stem["parent-link"] / "new child"),
                                  ("inside", fixture.case / "new-output")):
            with self.subTest(destination=name):
                completed = subprocess.run([sys.executable, "-B", str(self.script / "scripts/visual_review.py"),
                                            "--fixtures", str(fixture.root / "fixtures with spaces"),
                                            "--outdir", str(destination), "--family", "bokeh", "--case", "BOK-02"],
                                           capture_output=True, text=True)
                self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
                self.assertNotIn("Traceback (most recent call last)", completed.stderr)
        self.assertFalse((fixture.case / "new-output").exists())
        self.assertEqual(sentinel.read_bytes(), b"do-not-touch")
        fixture.assert_unchanged(self)

    def test_present_invalid_crops_differ_from_absence(self):
        invalid = {"string": "0,0,8,8", "bool": True, "negative": [-1, 0, 2, 2],
                   "inverted": [4, 8, 2, 1], "length": [0, 0, 2], "null": None}
        for name, value in invalid.items():
            with self.subTest(name=name):
                def mutate(fixture, value=value):
                    fixture.manifest["evidence"]["crop_boxes_native"]["review/critical-mid-far.png"] = value
                self.assert_bad("crop-" + name, mutate, "crop")
        fixture = self.fixture("missing-not-invalid")
        for name in ("review/critical-focus-contour.png", "review/critical-mid-far.png"):
            del fixture.manifest["evidence"]["crop_boxes_native"][name]
        fixture.save()
        completed = fixture.cli(script=self.script / "scripts/visual_review.py")
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads((fixture.output / "manifest.json").read_text())
        self.assertTrue(report["valid"])
        unavailable = [item for item in report["unavailable"] if "crop_coordinates" in item]
        self.assertEqual(len(unavailable), 2)
        self.assertEqual(report["counts"]["native_crop_pngs"], 2)
        self.assertFalse(report["complete_evidence"])
        fixture.assert_unchanged(self)

    def test_documented_identity_scope_is_narrow(self):
        self.assertFalse(review._documented_identity({}, {"layers": []}, Path("unused"), "edited-output:unrelated.png", "input.png"))
        self.assertFalse(review._documented_identity({"declared_no_op": {"reason": "documentation alone must not hide operations"}},
                                                     {"layers": [{"operations": [{"op": "exposure"}]}]}, Path("unused"),
                                                     "edited-output:edited.png", "input.png"))
        self.assertFalse(review._documented_identity({}, {"layers": []}, Path("unused"), "alternative:x", "input.png"))

    def test_audited_output_hash_mismatch_has_exit1(self):
        fixture = self.fixture("audited-bad-digest")
        fixture.manifest["expected"]["sha256"] = "0" * 64
        fixture.save()
        completed = fixture.cli(script=self.script / "scripts/visual_review.py")
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        result = json.loads(completed.stdout)
        self.assertFalse(result["valid"])
        self.assertTrue(any("output.sha256" in item for item in result["failing_checks"]))
        self.assertNotIn("Traceback (most recent call last)", completed.stderr)
        fixture.assert_unchanged(self)


class SemanticInventoryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="t408 semantic evidence ")
        self.root = Path(self.temp.name)
        self.package = self.root / "installed skill with spaces"
        shutil.copytree(SKILL, self.package, ignore=shutil.ignore_patterns("__pycache__"))
        self.executable = self.package / "scripts" / "visual_review.py"
        self.output_index = 0

    def tearDown(self):
        self.temp.cleanup()

    def bokeh(self, name):
        return AdversarialFixture(self.root / name)

    def fixture_family(self, name, family, case):
        root = self.root / name / "fixtures with spaces"
        shutil.copytree(SKILL / "examples" / "flagship" / family, root / family)
        return root, root / family / case / "manifest.json"

    def cli(self, root, family, case, render=False):
        self.output_index += 1
        out = self.root / f"semantic output {self.output_index}"
        return subprocess.run([sys.executable, "-B", str(self.executable),
                               "--fixtures", str(root if root.name == "fixtures with spaces" else root / "fixtures with spaces"),
                               "--family", family, "--outdir", str(out),
                               *(["--case", case] if case else []),
                               *(["--no-render"] if not render else [])], capture_output=True, text=True, timeout=300), out

    def assert_failure(self, fixture, text, code=1):
        fixture.save()
        completed = fixture.cli(script=self.executable)
        out = fixture.output
        self.assertEqual(completed.returncode, code, completed.stdout + completed.stderr)
        self.assertIn(text, completed.stdout + completed.stderr)
        self.assertNotIn("Traceback (most recent call last)", completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        self.assertFalse(report["valid"])
        self.assertTrue(any(text in value for value in report["failing_checks"]), text)
        fixture.assert_unchanged(self)

    def test_baseline_content_alias_and_branch_source_are_rejected(self):
        for key in ("input", "previous"):
            def duplicate(f, key=key):
                alternative = f.manifest["alternatives"][0]
                f.case.joinpath(alternative["output"]).write_bytes(f.case.joinpath(key + ".png").read_bytes())
                alternative["expected"]["sha256"] = file_sha(f.case / alternative["output"])
            fixture = self.bokeh("baseline-semantic-" + key)
            duplicate(fixture)
            self.assert_failure(fixture, "content_contrast")
        fixture = self.bokeh("literal-baseline-effect-input")
        fixture.manifest["alternatives"][0]["id"] = "normal-branch"
        fixture.manifest["alternatives"][0]["input"] = "baseline.png"
        fixture.save()
        completed = fixture.cli(script=self.executable)
        out = fixture.output
        self.assertEqual(completed.returncode, 2, completed.stderr)
        self.assertIn("baseline.png", completed.stderr)
        self.assertFalse((out / "manifest.json").exists())
        fixture.assert_unchanged(self)

    def test_real_identity_zero_and_empty_ops_proven_but_changed_output_rejected(self):
        for node_count in (0, 1):
            fixture = self.bokeh("real-neutral-identity-" + str(node_count))
            fixture.case.joinpath("edited.png").write_bytes(fixture.case.joinpath("input.png").read_bytes())
            fixture.manifest["declared_no_op"] = {
                "reason": "Explicit zero-effect control; no new effect or baseline contrast is claimed.",
                "scope": "edited-output:edited.png"}
            recipe = json.loads((fixture.case / "edit-recipe.json").read_text())
            recipe["layers"][0]["path"] = "input.png"
            if node_count:
                recipe["layers"][0]["operations"] = [{"op": "flagship.bokeh.depth", "version": 1,
                    "depth": "depth.png", "focus": 1.0, "depth_scale": 0.6,
                    "max_radius": 0, "aperture": "quadratic", "depth_tolerance": 0.025}]
                actual, _ = luma.render(recipe, fixture.case, "cpu")
                np.testing.assert_array_equal(luma.load(fixture.case / "input.png"), actual)
            else:
                recipe["layers"][0]["operations"] = []
            (fixture.case / "edit-recipe.json").write_text(json.dumps(recipe))
            fixture.manifest["evidence"]["edited_sha256"] = file_sha(fixture.case / "edited.png")
            fixture.save()
            completed = fixture.cli(script=self.executable)
            out = fixture.output
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads((out / "manifest.json").read_text())
            self.assertTrue(report["valid"], report["failing_checks"])
            fixture.assert_unchanged(self)
        fixture = self.bokeh("declared-noop-actually-changed")
        fixture.manifest["declared_no_op"] = {"reason": "Deliberately false declaration.", "scope": "edited-output:edited.png"}
        fixture.save()
        completed = fixture.cli(script=self.executable)
        out = fixture.output
        self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
        self.assertIn("not CPU/bitwise identity", completed.stderr)
        self.assertFalse((out / "manifest.json").exists())
        fixture.assert_unchanged(self)

    def neutral_identity_case(self, name, masked=False, alternative=False):
        fixture = self.bokeh(name)
        recipe = json.loads((fixture.case / "edit-recipe.json").read_text())
        recipe["layers"][0]["path"] = "input.png"
        recipe["layers"][0]["operations"] = [{"op": "flagship.bokeh.depth", "version": 1,
            "depth": "depth.png", "focus": 1.0, "depth_scale": 0.6,
            "max_radius": 0, "aperture": "quadratic", "depth_tolerance": 0.025}]
        if masked:
            recipe["layers"][0]["operations"][0]["mask"] = "mask.png"
        input_file = fixture.case / "input.png"
        actual, _ = luma.render(recipe, fixture.case, "cpu")
        np.testing.assert_array_equal(luma.load(input_file), actual)
        if alternative:
            output = "alt-neutral.png"
            target = fixture.case / output
            target.write_bytes(input_file.read_bytes())
            branch = fixture.manifest["alternatives"][0]
            branch.update(input="input.png", recipe="alt-neutral.json", output=output,
                          alternative_branch=True)
            branch["expected"]["sha256"] = file_sha(target)
            (fixture.case / "alt-neutral.json").write_text(json.dumps(recipe))
            scope = f"alternative:{branch['id']}"
        else:
            target = fixture.case / "edited.png"
            target.write_bytes(input_file.read_bytes())
            (fixture.case / "edit-recipe.json").write_text(json.dumps(recipe))
            fixture.manifest["evidence"]["edited_sha256"] = file_sha(target)
            scope = "edited-output:edited.png"
        fixture.manifest["declared_no_op"] = {
            "reason": "Neutral radius-zero control from this exact source; not a new effect or baseline comparison.",
            "scope": scope}
        fixture.save()
        return fixture, target, recipe

    def test_neutral_recipe_requires_matching_artifact_even_without_render(self):
        for alternative in (False, True):
            fixture, target, _ = self.neutral_identity_case(f"mismatched-neutral-{alternative}", alternative=alternative)
            with Image.open(target) as image:
                # Reencode the already neutral source while adding a different
                # profile, so metadata/container equality alone cannot mask this.
                edited = image.convert("RGBA")
                edited.putpixel((0, 0), (255, 0, 255, 255))
                edited.save(target, icc_profile=luma.SRGB)
            expected = target.read_bytes()
            self.assertNotEqual(expected, (fixture.case / "input.png").read_bytes())
            # Satisfy hashes so no mere SHA mismatch hides the actual content error.
            if alternative:
                fixture.manifest["alternatives"][0]["expected"]["sha256"] = file_sha(target)
            else:
                fixture.manifest["evidence"]["edited_sha256"] = file_sha(target)
            fixture.save()
            completed = fixture.cli(script=self.executable)
            self.assertNotEqual(completed.returncode, 0, f"neutral renderer accepted arbitrary edited content: {alternative}")
            self.assertIn("identity", completed.stderr)
            fixture.assert_unchanged(self)

    def test_masked_noop_source_render_and_artifact_are_all_exact(self):
        fixture, target, _ = self.neutral_identity_case("neutral-real-mask-accepted", masked=True)
        before = luma.load(fixture.case / "input.png")
        after = luma.load(target)
        np.testing.assert_array_equal(before, after)
        completed = fixture.cli(script=self.executable)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads((fixture.output / "manifest.json").read_text())
        self.assertTrue(report["valid"], report["failing_checks"])
        fixture.assert_unchanged(self)

    def test_alternative_neutral_source_and_output_must_also_match(self):
        fixture, target, _ = self.neutral_identity_case("neutral-real-alternative", alternative=True)
        with Image.open(target) as original:
            edited = original.convert("RGBA")
            edited.putpixel((0, 0), (255, 0, 255, 111))
            edited.save(target, icc_profile=luma.SRGB)
        fixture.manifest["alternatives"][0]["expected"]["sha256"] = file_sha(target)
        fixture.save()
        completed = fixture.cli(script=self.executable)
        self.assertNotEqual(completed.returncode, 0, "alternative accepted a different RGBA artifact from neutral input/render")
        self.assertIn("identity", completed.stderr)
        fixture.assert_unchanged(self)

    def test_backings_list_is_audited_and_shape_is_not_silently_dropped(self):
        root, metadata = self.fixture_family("backings-list-real", "procedural", "PRO-01")
        data = json.loads(metadata.read_text())
        self.assertIsInstance(data["evidence"]["backings"], list)
        completed, out = self.cli(root, "procedural", "PRO-01")
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        paths = data["evidence"]["backings"]
        controls = [check for check in report["families"][0]["checks"]
                    if str(check["name"]).startswith("backings[") and check["name"].endswith(".decodes")]
        self.assertEqual(len(controls), len(paths))
        root2, _ = self.fixture_family("backings-list-corrupt", "procedural", "PRO-01")
        root2.joinpath("procedural", "PRO-01", paths[0]).write_bytes(b"broken raster, not a missing path")
        completed, out = self.cli(root2, "procedural", "PRO-01")
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        self.assertFalse(report["valid"])
        self.assertTrue(any("decodes" in fail and paths[0] in fail for fail in report["failing_checks"]))
        root3, metadata = self.fixture_family("backings-list-shape", "procedural", "PRO-01")
        data = json.loads(metadata.read_text())
        data["evidence"]["backings"] = 99
        metadata.write_text(json.dumps(data))
        completed, out = self.cli(root3, "procedural", "PRO-01")
        self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
        self.assertFalse((out / "manifest.json").exists())

    def test_raw_natural_dimensions_typed_evidence_and_reviews(self):
        root, metadata = self.fixture_family("raw-dimensions", "print", "PRI-01")
        data = json.loads(metadata.read_text())
        axes = next(value["dimensions"] for value in data["auxiliary_inputs"].values() if "dimensions" in value)
        axes["raw"] = [value + 1 for value in axes["raw"]]
        metadata.write_text(json.dumps(data))
        completed, out = self.cli(root, "print", "PRI-01")
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        self.assertTrue(any("raw_dimensions" in item and "natural" in item for item in report["failing_checks"]))
        mutations = [("mask_overlay", {"bad": True}), ("delivery", ["review/contact-sheet.png"]),
                     ("previous_delivery", 42), ("delivery_dimensions", {"width": 240})]
        for index, (field, value) in enumerate(mutations):
            fixture = self.bokeh("typed-evidence-" + str(index))
            fixture.manifest["evidence"][field] = value
            fixture.save()
            completed = fixture.cli(script=self.executable)
            out = fixture.output
            self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
            self.assertNotIn("Traceback", completed.stderr)
            self.assertFalse((out / "manifest.json").exists())
        fixture = self.bokeh("typed-reviewer")
        fixture.manifest["review"]["reviewer"] = []
        fixture.save()
        completed = fixture.cli(script=self.executable)
        out = fixture.output
        self.assertEqual(completed.returncode, 2, completed.stderr)
        self.assertIn("review.reviewer", completed.stderr)
        fixture.assert_unchanged(self)

    def test_missing_output_and_generator_hash_rewrites_are_audit_failures(self):
        fixture = self.bokeh("output-image-missing-not-metadata")
        (fixture.case / "output.png").unlink()
        fixture.save()
        completed = fixture.cli(script=self.executable)
        out = fixture.output
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        self.assertFalse(report["valid"])
        self.assertTrue(any("output.exists" in item and "output.png" in item for item in report["failing_checks"]))
        fixture.assert_unchanged(self)
        root, metadata = self.fixture_family("forged-generator-siblings", "bokeh", "BOK-02")
        generator = root / "bokeh" / "generate.py"
        generator.write_text("#!/usr/bin/env python3\n# CC0-1.0 dedication: fake\nprint('not a generator')\n")
        data = json.loads(metadata.read_text())
        data["generator"]["sha256"] = file_sha(generator)
        metadata.write_text(json.dumps(data))
        completed, out = self.cli(root, "bokeh", "BOK-02")
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        self.assertTrue(any("generator.artifact_anchor" in fail for fail in report["failing_checks"]))
        self.assertTrue(any("generator.sibling_anchor" in fail for fail in report["failing_checks"]))

    def test_alternative_criteria_and_absence(self):
        fixture = self.bokeh("typed-alternative-evidence")
        fixture.manifest["alternatives"][0]["expected"]["numeric"] = "valid-looking-string"
        fixture.save()
        completed = fixture.cli(script=self.executable)
        out = fixture.output
        self.assertEqual(completed.returncode, 2, completed.stderr)
        self.assertIn("expected.numeric", completed.stderr)
        fixture.assert_unchanged(self)
        report = review.build(families=["procedural"], cases=["PRO-03"], outdir=self.root / "missing-alt-criteria", render=False)
        self.assertTrue(report["valid"])
        self.assertTrue(any("worley-gated.numeric.available" in item for item in report["unavailable"]))


    def test_generator_names_never_replace_canonical_bytes_and_hash(self):
        fixture = self.bokeh("generator-literal-names-single")
        generator = fixture.family / "generate.py"
        generator.write_text("#!/usr/bin/env python3\n# CC0-1.0 dedication: fake copy\n"
                             "print('BOK-02 input.png output.png recipe.json previous.png')\n")
        fixture.manifest["generator"]["sha256"] = file_sha(generator)
        self.assert_failure(fixture, "artifact_anchor")
        root, metadata = self.fixture_family("generator-literal-names-family", "bokeh", "BOK-02")
        generator = root / "bokeh" / "generate.py"
        generator.write_text("#!/usr/bin/env python3\n# CC0-1.0 dedicated fake\n"
                             "print('BOK-01 BOK-02 BOK-03 input.png output.png recipe.json')\n")
        for manifest_path in root.glob("bokeh/*/manifest.json"):
            data = json.loads(manifest_path.read_text())
            data["generator"]["sha256"] = file_sha(generator)
            manifest_path.write_text(json.dumps(data))
        completed, out = self.cli(root, "bokeh", None)
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        self.assertFalse(report["valid"])
        self.assertEqual(report["counts"]["by_family"]["bokeh"], 3)
        self.assertTrue(any("generator.artifact_anchor" in item for item in report["failing_checks"]))
        self.assertTrue(all(not case["valid"] for case in report["families"]))

    def test_renamed_baseline_payload_is_rejected_by_actual_pixels(self):
        fixture = self.bokeh("baseline-renamed-real-pixels")
        fixture.case.joinpath("alt-source.png").write_bytes(fixture.case.joinpath("baseline.png").read_bytes())
        fixture.manifest["source_sha256"]["alt-source.png"] = file_sha(fixture.case / "alt-source.png")
        alternative = fixture.manifest["alternatives"][0]
        alternative.update(id="normal-branch", input="alt-source.png")
        fixture.save()
        completed, out = self.cli(fixture.root, "bokeh", "BOK-02")
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        report = json.loads((out / "manifest.json").read_text())
        self.assertFalse(report["valid"])
        self.assertTrue(any("baseline_source" in fail and "baseline.png" in fail
                            for fail in report["failing_checks"]), report["failing_checks"])
        fixture.assert_unchanged(self)

    def test_normal_identity_needs_scope_and_positive_scoped_identity_passes(self):
        def neutral_recipe(name):
            fixture = self.bokeh(name)
            alias = fixture.manifest["alternatives"][0]
            alias.update(id="normal-branch", input="input.png", recipe="normal-recipe.json", output="normal-output.png")
            recipe = {"version": 1, "size": alias["expected"]["size"], "layers": [{"type": "image", "path": "input.png",
                "operations": [{"op": "flagship.bokeh.depth", "version": 1, "depth": "depth.png",
                    "focus": 1.0, "depth_scale": 0.6, "max_radius": 0,
                    "aperture": "quadratic", "depth_tolerance": 0.025}]}]}
            (fixture.case / "normal-recipe.json").write_text(json.dumps(recipe))
            (fixture.case / "normal-output.png").write_bytes((fixture.case / "input.png").read_bytes())
            actual, _ = luma.render(recipe, fixture.case, "cpu")
            np.testing.assert_array_equal(luma.load(fixture.case / "input.png"), actual)
            alias["expected"]["sha256"] = file_sha(fixture.case / "normal-output.png")
            fixture.save()
            return fixture
        fixture = neutral_recipe("ordinary-identity-missing-scope")
        completed, out = self.cli(fixture.root, "bokeh", "BOK-02")
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        data = json.loads((out / "manifest.json").read_text())
        self.assertTrue(any("identity_declaration" in fail for fail in data["failing_checks"]), data["failing_checks"])
        fixture.assert_unchanged(self)
        fixture = neutral_recipe("ordinary-identity-with-scope")
        fixture.manifest["declared_no_op"] = {"reason": "Explicit neutral duplicate; not an independent effect.",
                                              "scope": "alternative:normal-branch"}
        fixture.save()
        completed = fixture.cli(script=self.executable)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertTrue(json.loads((fixture.output / "manifest.json").read_text())["valid"])
        fixture.assert_unchanged(self)

    def test_rendered_review_control_cannot_be_an_effect_source(self):
        fixture = self.bokeh("review-contact-sheet-as-source")
        recipe_file = fixture.case / "recipe.json"
        recipe = json.loads(recipe_file.read_text())
        recipe["layers"][0]["path"] = "review/contact-sheet.png"
        recipe_file.write_text(json.dumps(recipe))
        fixture.save()
        completed, out = self.cli(fixture.root, "bokeh", "BOK-02")
        self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
        self.assertIn("cannot become a new effect source", completed.stderr)
        self.assertIn("review/contact-sheet.png", completed.stderr)
        self.assertFalse((out / "manifest.json").exists())
        self.assertFalse(any(out.rglob("*.json")))
        fixture.assert_unchanged(self)


if __name__ == "__main__":
    unittest.main()
