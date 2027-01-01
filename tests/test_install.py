from hashlib import sha256
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml


REPO = Path(__file__).resolve().parents[1]


class PackageTest(unittest.TestCase):
    def test_manifests_and_relative_links(self):
        manifests = sorted((REPO / "skills").glob("*/SKILL.md"))
        self.assertTrue(manifests)
        for manifest in manifests:
            with self.subTest(skill=manifest.parent.name):
                package = manifest.parent
                self.assertEqual(list(package.rglob("SKILL.md")), [manifest])
                entry = manifest.read_text()
                frontmatter = re.match(r"^---\n(.*?)\n---(?:\n|$)", entry, re.S)
                self.assertIsNotNone(frontmatter)
                metadata = yaml.safe_load(frontmatter.group(1))
                self.assertEqual(metadata["name"], package.name)
                self.assertRegex(package.name, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
                self.assertLessEqual(len(package.name), 64)
                description = metadata["description"]
                self.assertIsInstance(description, str)
                self.assertTrue(description.strip())
                self.assertLessEqual(len(description), 1024)
                if package.name == "helix-design":
                    self.assertLess(len(entry.splitlines()), 150)

                for document in package.rglob("*.md"):
                    for link in re.findall(r"\[[^\]\n]*\]\(([^)\s]+)\)", document.read_text()):
                        uri = urlsplit(link)
                        if uri.scheme or uri.netloc:
                            continue
                        target = (document.parent / unquote(uri.path)).resolve() if uri.path else document
                        self.assertTrue(target.is_relative_to(package), (document, link))
                        self.assertTrue(target.exists(), (document, link))
                        if uri.fragment:
                            headings = re.findall(r"^#{1,6} (.*)$", target.read_text(), re.M)
                            slugs = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
                            self.assertIn(unquote(uri.fragment), slugs, (document, link))


class InstallerTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="helix skills ")
        self.addCleanup(scratch.cleanup)
        self.project = Path(scratch.name) / "checkout"
        self.project.mkdir()
        self.installer = self.project / "install.sh"
        shutil.copyfile(REPO / "install.sh", self.installer)
        for name in ("alpha", "beta"):
            package = self.project / "skills" / name
            package.mkdir(parents=True)
            (package / "SKILL.md").write_text(name)
            (package / "reference.md").write_text(f"{name} guide")
        self.root = Path(scratch.name) / "test home"
        self.shared = self.root / ".agents/skills"
        self.claude = self.root / ".claude/skills"
        self.env = dict(os.environ, HELIX_INSTALL_HOME=str(self.root))

    def run_menu(self, answers, expected=0, args=()):
        result = subprocess.run(
            ["sh", str(self.installer), *args],
            input=answers,
            text=True,
            encoding="utf-8",
            capture_output=True,
            cwd=self.project.parent,
            env=self.env,
            timeout=10,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_discovers_second_skill_and_installs_every_client(self):
        output = self.run_menu("bad\n2\n1\n")
        self.assertIn("Opción inválida", output)
        for loader in (self.shared, self.claude):
            self.assertFalse((loader / "alpha").exists())
            self.assertEqual((loader / "beta/SKILL.md").read_text(), "beta")
            self.assertEqual((loader / "beta/reference.md").read_text(), "beta guide")
            self.assertFalse((loader / ".helix-install.lock").exists())

    def test_all_flag_installs_every_skill_and_confirms_updates(self):
        output = self.run_menu("", args=("--all",))
        self.assertNotIn("Elige la skill", output)
        for loader in (self.shared, self.claude):
            for name in ("alpha", "beta"):
                self.assertEqual((loader / name / "reference.md").read_text(), f"{name} guide")

        source = self.project / "skills/alpha/reference.md"
        source.write_text("new guide")
        output = self.run_menu("s\n\n", args=("--all",))
        self.assertEqual(output.count("¿Actualizar?"), 2)
        self.assertEqual((self.shared / "alpha/reference.md").read_text(), "new guide")
        self.assertEqual((self.claude / "alpha/reference.md").read_text(), "alpha guide")
        self.assertEqual(output.count("Al día"), 2)

    def test_all_menu_installs_only_chosen_client(self):
        self.run_menu("3\n3\n")
        for name in ("alpha", "beta"):
            self.assertEqual((self.claude / name / "SKILL.md").read_text(), name)
        self.assertFalse(self.shared.exists())

    def test_all_reports_failure_and_preserves_symlink(self):
        self.shared.mkdir(parents=True)
        destination = self.shared / "alpha"
        target = self.project / "skills/beta"
        destination.symlink_to(target, target_is_directory=True)
        self.run_menu("", expected=1, args=("--all",))
        self.assertEqual(destination.readlink(), target)
        self.assertEqual((self.shared / "beta/SKILL.md").read_text(), "beta")
        self.assertEqual((self.claude / "alpha/SKILL.md").read_text(), "alpha")
        self.assertEqual((self.claude / "beta/SKILL.md").read_text(), "beta")

    def test_all_failed_replacement_restores_previous_copy(self):
        self.run_menu("", args=("--all",))
        (self.project / "skills/alpha/reference.md").write_text("new guide")
        mock_bin = self.project / "mock-bin"
        mock_bin.mkdir()
        move = mock_bin / "mv"
        move.write_text('#!/bin/sh\ncase "$1" in */new) exit 1 ;; esac\nexec /bin/mv "$@"\n')
        move.chmod(0o700)
        self.env["PATH"] = os.pathsep.join((str(mock_bin), os.defpath))

        self.run_menu("s\ns\n", expected=1, args=("--all",))
        for loader in (self.shared, self.claude):
            self.assertEqual((loader / "alpha/reference.md").read_text(), "alpha guide")
            self.assertFalse((loader / ".helix-install.lock").exists())

    def test_invalid_arguments_fail_before_install(self):
        for args in (("--unknown",), ("--all", "--all")):
            with self.subTest(args=args):
                self.assertIn("Uso:", self.run_menu("", expected=1, args=args))
                self.assertFalse(self.root.exists())

    def test_codex_and_gemini_share_one_copy(self):
        self.run_menu("1\n2\n")
        output = self.run_menu("1\n4\n")
        self.assertIn("Al día", output)
        self.assertNotIn("¿Actualizar?", output)
        self.assertFalse(self.claude.exists())

    def test_update_requires_confirmation(self):
        self.run_menu("1\n3\n")
        old = self.claude / "alpha" / "reference.md"
        (self.project / "skills/alpha/reference.md").write_text("new guide")

        self.assertIn("¿Actualizar?", self.run_menu("1\n3\n\n"))
        self.assertEqual(old.read_text(), "alpha guide")
        self.run_menu("1\n3\ns\n")
        self.assertEqual(old.read_text(), "new guide")
        self.assertFalse(self.shared.exists())

    def test_cancel_and_eof_do_not_create_install_root(self):
        for answers in ("", "0\n", "1\n0\n"):
            with self.subTest(answers=answers):
                self.run_menu(answers)
                self.assertFalse(self.root.exists())

    def test_existing_symlink_is_preserved(self):
        self.shared.mkdir(parents=True)
        destination = self.shared / "alpha"
        target = self.project / "skills/beta"
        destination.symlink_to(target, target_is_directory=True)

        self.run_menu("1\n2\n", expected=1)
        self.assertEqual(destination.readlink(), target)
        self.assertEqual((destination / "SKILL.md").read_text(), "beta")

    def test_failed_replacement_restores_previous_copy(self):
        self.run_menu("1\n2\n")
        (self.project / "skills/alpha/reference.md").write_text("new guide")

        mock_bin = self.project / "mock-bin"
        mock_bin.mkdir()
        move = mock_bin / "mv"
        move.write_text('#!/bin/sh\ncase "$1" in */new) exit 1 ;; esac\nexec /bin/mv "$@"\n')
        move.chmod(0o700)
        self.env["PATH"] = os.pathsep.join((str(mock_bin), os.defpath))

        self.run_menu("1\n2\ns\n", expected=1)
        self.assertEqual((self.shared / "alpha/reference.md").read_text(), "alpha guide")
        self.assertFalse((self.shared / ".helix-install.lock").exists())


def file_hashes(root):
    """Hash a package without depending on paths or modification times."""
    root = Path(root)
    return {
        path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def imported_version(distribution):
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return "not installed"


class RealInstalledWorkflowTest(unittest.TestCase):
    """Run actual installed packages, never the test installer used above.

    This class tests local capability and byte identity. It deliberately makes
    no independent visual, GPU, browser, network-isolation or release claim.
    """

    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory(prefix="real installed skills ")
        cls.addClassCleanup(scratch.cleanup)
        cls.root = Path(scratch.name)
        cls.checkout = cls.root / "source checkout with spaces"
        shutil.copytree(REPO, cls.checkout, ignore=shutil.ignore_patterns(
            ".git", ".hypercoop", "__pycache__", "*.pyc"))
        cls.install_home = cls.root / "install home with spaces"
        cls.cwd = cls.root / "different working directory with spaces"
        cls.cwd.mkdir()
        # Chromium adds two nested temporary components to its Unix singleton
        # socket. Source/install paths still contain spaces, but its TMPDIR must
        # be shorter than either; this does not skip or bypass an optional check.
        command_temp = tempfile.TemporaryDirectory(prefix="h5", dir=Path.home())
        cls.addClassCleanup(command_temp.cleanup)
        cls.environment = dict(os.environ, HELIX_INSTALL_HOME=str(cls.install_home),
                               HOME=str(cls.root / "home"), TMPDIR=str(command_temp.name))
        subprocess.run(["sh", str(cls.checkout / "install.sh"), "--all"],
                       input="", text=True, capture_output=True, cwd=cls.cwd,
                       env=cls.environment, check=True, timeout=90)
        cls.shared = cls.install_home / ".agents/skills"
        cls.claude = cls.install_home / ".claude/skills"
        cls.design = cls.shared / "helix-design"
        cls.luma = cls.shared / "helix-luma"
        cls.validator = cls.design / "scripts/validate_references.py"
        cls.cli = [sys.executable, "-B", str(cls.luma / "scripts/luma.py")]
        versions = {name: imported_version(name) for name in ("PyYAML", "Pillow", "numpy")}
        print(f"REQUIRED_RUNTIME python={sys.version.split()[0]} packages={json.dumps(versions, sort_keys=True)}", flush=True)

    def run_cli(self, command, expected=0, timeout=90):
        """Use the existing 90-second CLI budget, not a replacement timeout."""
        result = subprocess.run(command, cwd=self.cwd, env=self.environment,
                                text=True, capture_output=True, timeout=timeout)
        diagnostics = result.stdout + result.stderr
        if result.returncode != expected and "--report" in command:
            report_path = Path(command[command.index("--report") + 1])
            if report_path.is_file():
                try:
                    report = json.loads(report_path.read_text())
                    diagnostics += json.dumps(report.get("references", []), indent=2)
                except (OSError, ValueError):
                    pass
        self.assertEqual(result.returncode, expected, diagnostics)
        return result

    def run_python(self, script, *arguments, timeout=90):
        return self.run_cli([sys.executable, "-B", str(script), *map(str, arguments)], timeout=timeout)

    def assert_install_matches_sources(self, skill):
        source = file_hashes(self.checkout / "skills" / skill)
        self.assertTrue(source)
        for loader in (self.shared, self.claude):
            with self.subTest(skill=skill, loader=loader):
                self.assertEqual(source, file_hashes(loader / skill))
        return source

    def test_real_install_contains_every_source_file(self):
        """Hash all required files, including schemas, demos and references."""
        for name in ("helix-design", "helix-luma"):
            source = self.assert_install_matches_sources(name)
            if name == "helix-design":
                index = self.design / "references/executable/INDEX.md"
                references = list(index.parent.rglob("reference.json"))
                self.assertEqual(len(references), 12)
                self.assertEqual(file_hashes(index.parent), file_hashes(self.checkout / "skills" / name / "references/executable"))
                self.assertTrue(index.is_file(), index)
            else:
                references = self.luma / "references"
                self.assertTrue(references.is_dir(), references)
                self.assertTrue(any(references.glob("*.md")))
            self.assertIn("SKILL.md", source)
            print(f"PACKAGED {name}: {len(source)} byte-identical files in both loaders; "
                  f"required {'INDEX and references' if name == 'helix-design' else 'references'} included", flush=True)
        for name in ("helix-design", "helix-luma"):
            self.assertEqual(file_hashes(REPO / "skills" / name), file_hashes(self.checkout / "skills" / name))

    def test_complete_read_only_corpus_does_not_mutate_installed_sources(self):
        original = self.design / "references/executable"
        original_hashes = file_hashes(original)
        work = self.root / "complete copied corpus/executable"
        shutil.copytree(original, work)
        read_only_inputs = file_hashes(work)
        for path in work.rglob("*"):
            if path.is_file():
                path.chmod(path.stat().st_mode & ~0o222)
        report = self.root / "own evidence/complete corpus.json"
        command = [sys.executable, "-B", str(self.validator),
                   "--root", str(work), "--complete", "--initial-corpus",
                   "--report", str(report)]
        result = self.run_cli(command)
        payload = json.loads(report.read_text())
        self.assertEqual(payload["state"], "pass", result.stdout + result.stderr)
        self.assertEqual(payload["offline_proof"], "not_proven")
        self.assertEqual(payload["coverage"]["state"], "pass")
        self.assertEqual(payload["initial_corpus"]["state"], "pass")
        self.assertEqual(len(payload["references"]), 12)
        self.assertEqual(sum(len(item["errors"]) for item in payload["references"]), 0)
        self.assertGreaterEqual(len({item["atlas_base"] for item in payload["references"]}), 6)
        self.assertEqual({item["medium"] for item in payload["references"]},
                         {"web", "native-gui", "static"})
        for item in payload["references"]:
            for check in item.get("optional_checks", []):
                print(f"REFERENCE_OPTIONAL {item['reference_id']} {check['check_id']}: "
                      f"state={check['state']} exit={check.get('exit_code')} "
                      f"output={check.get('output') or 'no optional command output'}", flush=True)
        self.assertEqual(file_hashes(work), read_only_inputs)
        self.assertEqual(file_hashes(original), original_hashes)
        self.assertEqual(file_hashes(original), file_hashes(self.claude / "helix-design/references/executable"))
        print("COMPLETE_CORPUS 12 references, six bases, three media; state=pass; errors=0; offline_proof=not_proven", flush=True)

    def test_index_is_not_written_without_explicit_opt_in(self):
        """Use the actual --root/--report/--generate-index contract, not an invented output-root."""
        source = self.design / "references/executable/swiss-availability"
        original = file_hashes(self.design)
        work = self.root / "index opt-in corpus"
        work.mkdir()
        shutil.copytree(source, work / source.name)
        shutil.copy2(source.parent / "schema.json", work / "schema.json")
        self.assertFalse((work / "INDEX.md").exists())
        read_only_inputs = file_hashes(work)
        for path in work.rglob("*"):
            if path.is_file():
                path.chmod(path.stat().st_mode & ~0o222)
        self.run_python(self.validator, "--root", work, "--report", self.root / "own evidence/index before.json")
        self.assertFalse((work / "INDEX.md").exists(), "validation silently generated INDEX.md")
        self.assertEqual(file_hashes(work), read_only_inputs)
        self.run_python(self.validator, "--root", work, "--generate-index",
                        "--report", self.root / "own evidence/index opted in.json")
        index = work / "INDEX.md"
        self.assertTrue(index.is_file(), "explicit --generate-index did not write canonical INDEX.md")
        self.assertIn("`swiss-availability`", index.read_text())
        self.assertIn("[demo/index.html](swiss-availability/demo/index.html)", index.read_text())
        without_index = {name: digest for name, digest in file_hashes(work).items() if name != "INDEX.md"}
        self.assertEqual(without_index, read_only_inputs)
        self.assertEqual(file_hashes(self.design), original)

    def test_installed_marea_and_interference_demos_use_separate_outputs(self):
        demo = self.root / "Marea installed demo"
        result = self.run_python(self.luma / "examples/local/run_marea.py", demo)
        self.assertEqual(len(json.loads(result.stdout)), 5)
        source = demo / "marea-source.png"
        before = sha256(source.read_bytes()).digest()
        inspected = self.run_cli([*self.cli, "inspect", str(source)])
        self.assertEqual(json.loads(inspected.stdout)["size"], [1200, 800])
        output = self.root / "Marea independently rendered.png"
        self.run_cli([*self.cli, "render", str(demo / "marea-edit.json"), str(output), "--backend", "cpu"])
        self.assertEqual(output.read_bytes(), (demo / "marea-edited.png").read_bytes())
        self.assertEqual(sha256(source.read_bytes()).digest(), before)
        self.assertFalse((self.luma / "examples/local/marea-source.png").exists())

        # The standalone CPU demo receives its output explicitly; the package
        # can remain read-only regardless of the caller's working directory.
        script = self.luma / "examples/interference.py"
        before_script = sha256(script.read_bytes()).digest()
        rendered = self.root / "interference output.png"
        self.run_python(script, rendered, "--width", "360", "--height", "200", "--phase", "0.6")
        from PIL import Image
        with Image.open(rendered) as image:
            self.assertEqual(image.size, (360, 200))
        self.assertEqual(sha256(script.read_bytes()).digest(), before_script)

    def test_installed_cpu_cli_and_visual_review_preserve_fixture_hashes(self):
        fixture = self.luma / "examples/flagship/optics/OPT-01"
        fixture_hashes = file_hashes(fixture)
        copied_input = self.root / "read-only OPT-01 inputs"
        copied_input.mkdir()
        for name in ("input.png", "recipe.json"):
            shutil.copy2(fixture / name, copied_input / name)
        input_hashes = file_hashes(copied_input)
        for path in copied_input.iterdir():
            path.chmod(0o444)
        manifest = json.loads((fixture / "manifest.json").read_text())
        inspected = self.run_cli([*self.cli, "inspect", str(copied_input / "input.png")])
        self.assertEqual(json.loads(inspected.stdout)["size"], manifest["expected"]["size"])
        preview = self.root / "OPT-01 preview.png"
        final = self.root / "OPT-01 full.png"
        edited_preview = self.root / "OPT-01 edited preview.png"
        self.run_cli([*self.cli, "render", str(copied_input / "recipe.json"),
                      str(preview), "--preview", "40", "--backend", "cpu"])
        self.run_cli([*self.cli, "render", str(copied_input / "recipe.json"),
                      str(final), "--backend", "cpu"])
        from PIL import Image
        with Image.open(preview) as image:
            self.assertEqual(image.size, (40, 40))
        self.assertEqual(sha256(final.read_bytes()).hexdigest(), manifest["expected"]["sha256"])
        # Exercise the documented local halation edit, with a named edited
        # recipe rather than claiming that the canonical hash belongs to it.
        recipe = json.loads((copied_input / "recipe.json").read_text())
        operations = [operation for layer in recipe["layers"] for operation in layer["operations"]]
        halation = next(op for op in operations if op["op"] == "flagship.optics.halation")
        halation["amount"] = 0.45
        editable_case = self.root / "OPT-01 editable copy"
        editable_case.mkdir()
        for name in ("input.png", "recipe.json"):
            shutil.copyfile(copied_input / name, editable_case / name)
        editable_input_hash = sha256((editable_case / "input.png").read_bytes()).digest()
        edited = editable_case / "amount-0.45.json"
        edited.write_text(json.dumps(recipe, indent=2) + "\n")
        self.run_cli([*self.cli, "render", str(edited), str(edited_preview),
                      "--preview", "40", "--backend", "cpu"])
        self.assertNotEqual(preview.read_bytes(), edited_preview.read_bytes())
        self.assertEqual(sha256((editable_case / "input.png").read_bytes()).digest(), editable_input_hash)
        self.assertEqual(file_hashes(copied_input), input_hashes)
        self.assertEqual(file_hashes(fixture), fixture_hashes)
        self.assertEqual(sha256(final.read_bytes()).hexdigest(), manifest["expected"]["sha256"])
        catalog = self.run_cli([*self.cli, "catalog", "counts"])
        counts = json.loads(catalog.stdout)
        self.assertGreater(counts["entries"], 0)
        self.assertGreater(counts["states"]["local"], 0)

        review = self.root / "review parent/OPT-03 sheet"
        review.parent.mkdir()
        flagship_hashes = file_hashes(self.luma / "examples/flagship")
        self.run_python(self.luma / "scripts/visual_review.py",
                        "--fixtures", self.luma / "examples/flagship",
                        "--outdir", review, "--family", "optics", "--case", "OPT-03")
        evidence = json.loads((review / "manifest.json").read_text())
        self.assertTrue(evidence["valid"])
        self.assertFalse(evidence["visual_inspection_complete"])
        self.assertEqual(file_hashes(self.luma / "examples/flagship"), flagship_hashes)
        print("LUMA_CPU catalog/inspect/render, --preview 40, --backend cpu and OPT-03 real review executed; no visual approval", flush=True)

    def test_safe_fixture_builder_uses_explicit_seed_and_output(self):
        script = self.luma / "examples/flagship/optics/generate.py"
        package_hashes = file_hashes(self.luma)
        output = self.root / "generated flagship fixtures"
        result = self.run_python(script, "--fixture", "OPT-01", "--seed", "101", "--out", output)
        manifest = json.loads((output / "OPT-01/manifest.json").read_text())
        self.assertEqual(manifest["seed"], 101)
        self.assertEqual(manifest["review"]["status"], "unreviewed")
        self.assertEqual(manifest["expected"]["sha256"], sha256((output / "OPT-01/output.png").read_bytes()).hexdigest())
        self.assertEqual(file_hashes(self.luma), package_hashes)
        self.assertIn("OPT-01", result.stdout)
        print("SAFE_BUILDER --fixture OPT-01 --seed 101 --out <private>; review=unreviewed", flush=True)

    def test_optional_opencv_grabcut(self):
        if importlib.util.find_spec("cv2") is None:
            self.skipTest("OpenCV cv2 is not manually installed; optional GrabCut unavailable (required CPU algorithms still ran)")
        import cv2
        import numpy as np
        module = importlib.util.spec_from_file_location("installed_selection", self.luma / "scripts/selection.py")
        selection = importlib.util.module_from_spec(module)
        module.loader.exec_module(selection)
        pixels = np.zeros((60, 80, 4), dtype=np.float32)
        pixels[15:52, 25:56, :3] = (30 / 255, 40 / 255, 50 / 255)
        pixels[..., 3] = 1
        foreground = np.zeros((60, 80), dtype=np.uint8)
        foreground[25:35, 35:45] = 1
        background = np.zeros((60, 80), dtype=np.uint8)
        background[0, 0] = 1
        result = selection.grabcut(pixels, [15, 8, 65, 52], foreground, background)
        self.assertTrue(np.all(result[25:35, 35:45] == 1))
        print(f"OPTIONAL_OPENCV available version={cv2.__version__}; real GrabCut executed", flush=True)

    def test_optional_wgpu_adapter_probe(self):
        if importlib.util.find_spec("wgpu") is None:
            self.skipTest("wgpu module not installed; no physical GPU adapter or GPU execution observed")
        result = subprocess.run([sys.executable, "-B", str(self.luma / "scripts/visual_review.py"), "--list-gpus"],
                                cwd=self.cwd, env=self.environment, text=True,
                                capture_output=True, timeout=45)
        if result.returncode:
            self.skipTest(f"wgpu adapter unavailable; real --list-gpus exit {result.returncode}: {result.stdout + result.stderr}")
        adapters = json.loads(result.stdout)
        if not adapters:
            self.skipTest("wgpu installed but real --list-gpus reported no adapters; no GPU execution claimed")
        print(f"OPTIONAL_WGPU adapters={json.dumps(adapters, sort_keys=True)}; discovery only, not a render/performance pass", flush=True)

    def test_optional_playwright_chromium_probe(self):
        if importlib.util.find_spec("playwright") is None:
            self.skipTest("Playwright module not installed; no Chromium installation or browser/site evaluation claimed")
        probe = r"""
import json
from playwright.sync_api import sync_playwright
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    try:
        page = browser.new_page()
        page.set_content('<main id="probe">local availability probe</main>')
        print(json.dumps({'browser': browser.browser_type.name, 'version': browser.version,
                          'text': page.locator('#probe').inner_text()}))
    finally:
        browser.close()
"""
        try:
            result = subprocess.run([sys.executable, "-B", "-c", probe], cwd=self.cwd,
                                    env=self.environment, text=True, capture_output=True, timeout=45)
        except subprocess.TimeoutExpired as exc:
            self.skipTest(f"Playwright Chromium availability probe exceeded 45 seconds: {exc}")
        if result.returncode:
            self.skipTest(f"Playwright installed but Chromium unavailable; real launch exit {result.returncode}: {result.stdout + result.stderr}")
        report = json.loads(result.stdout)
        self.assertEqual(report["text"], "local availability probe")
        print(f"OPTIONAL_PLAYWRIGHT browser_probe={json.dumps(report, sort_keys=True)}; availability only, not site visual QA", flush=True)


if __name__ == "__main__":
    unittest.main()
