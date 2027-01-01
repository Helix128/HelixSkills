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

from PIL import Image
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
        generator.write_text(
            "#!/usr/bin/env python3\n"
            "# CC0-1.0 dedication: HelixSkills contributors waive these original test pixels.\n"
            "print('not executed; fixture establishes provenance only')\n",
            encoding="utf-8")
        for name, color in (("input.png", (42, 80, 130, 255)),
                            ("previous.png", (40, 82, 130, 255))):
            image = Image.new("RGBA", (8, 6), color)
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
            "seed": 4, "input": "input.png", "input_sha256": file_sha(self.case / "input.png"),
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
                with Image.open(self.root / "one/result with spaces" / artifact["path"]) as crop:
                    self.assertGreaterEqual(crop.width, 300)
                    self.assertGreaterEqual(crop.height, 80)
                    # All 4x4 native edge pixels survive the declared integer zoom.
                    self.assertGreater(crop.convert("RGB").getcolors(maxcolors=4096).__len__(), 2)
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

    def test_missing_metadata_source_and_incompatible_license_fail_precisely(self):
        cases = (("license_permission", "license.permission"),
                 ("attribution", "schema.attribution"),
                 ("origin", "origin.kind"))
        for index, (field, failure) in enumerate(cases):
            with self.subTest(field=field):
                fixture = TemporaryFixture(self.root / str(index))
                fixture.manifest.pop(field)
                fixture.save()
                result = fixture.build(self.root / str(index))
                self.assertFalse(result["valid"])
                self.assertTrue(any(failure in item for item in result["failing_checks"]), result["failing_checks"])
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
        result = fixture.build(self.root / "seed")
        self.assertFalse(result["valid"])
        self.assertTrue(any("generator.seed" in item for item in result["failing_checks"]))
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
        fixture = TemporaryFixture(self.root / "bad-box")
        fixture.manifest["evidence"]["crop_boxes_native"]["review/critical-alias.png"] = [99, 0, 101, 2]
        fixture.save()
        result = fixture.build(self.root / "bad-box")
        self.assertFalse(result["valid"])
        self.assertTrue(any("outside oriented output" in item for item in result["failing_checks"]))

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


if __name__ == "__main__":
    unittest.main()
