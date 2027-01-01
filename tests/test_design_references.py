import copy
import http.client
import importlib.util
import json
import os
import re
import socket
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest import mock
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
EXECUTABLE = ROOT / "skills/helix-design/references/executable"
INDEX = EXECUTABLE / "INDEX.md"
PACKAGE = EXECUTABLE / "swiss-availability"
VALIDATOR_PATH = ROOT / "skills/helix-design/scripts/validate_references.py"
SPEC = importlib.util.spec_from_file_location("validate_references", VALIDATOR_PATH)
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)
SCHEMA = json.loads((EXECUTABLE / "schema.json").read_text(encoding="utf-8"))


class ReferenceFixture(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory(prefix="design-reference-test-")
        self.temp = Path(self._temp.name)
        self.copy_counter = 0

    def tearDown(self):
        self._temp.cleanup()

    def copy_package(self, reference_id="swiss-availability", native=False):
        self.copy_counter += 1
        destination = self.temp / f"copy-{self.copy_counter}" / reference_id
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            PACKAGE,
            destination,
            ignore=shutil.ignore_patterns("reference-transfer.trace.json", "offline-run.json", "__pycache__"),
        )
        data = json.loads((destination / "reference.json").read_text(encoding="utf-8"))
        data["id"] = reference_id
        data["optional_checks"] = []
        (destination / "DEMO.md").write_text(
            "# Synthetic validation fixture\n\n[Demo](demo/index.html) and [verification](verify).\n",
            encoding="utf-8",
        )
        if native:
            self.make_native(destination, data)
        self.save(destination, data)
        return destination, data

    def make_native(self, package, data):
        data["medium"] = "native-gui"
        data["demo"]["entrypoint"] = "demo/native.py"
        data["native_shell"] = {
            "implementation": "original",
            "shell_kind": "desktop",
            "adapter": "tkinter",
            "adapter_version": "8.6",
            "entrypoint": "demo/native.py",
            "runtime": "Python/Tk synthetic structural fixture",
            "runtime_version_floor": "3.9",
            "dependencies": [],
            "dependency_lock": "demo/dependencies.lock.json",
            "core_model_entrypoint": "demo/core.py",
            "main_flow": ["availability", "select", "announce"],
            "shell_check_id": "verify-swiss-availability",
        }
        data["headless_core"] = {
            "entrypoint": "demo/core.py",
            "expected_artifact_ids": ["expected-time-led-state", "expected-day-led-state"],
            "verification_check_id": "verify-swiss-availability",
        }
        (package / "demo/native.py").write_text(
            "import tkinter as tk\n"
            "import core\n"
            "def availability():\n"
            "    return core.build_result\n"
            "def select():\n"
            "    return availability\n"
            "def announce():\n"
            "    return select\n"
            "class SyntheticNativeAvailability(tk.Frame):\n"
            "    def __init__(self, master=None):\n"
            "        super().__init__(master)\n"
            "        self.availability = availability\n"
            "        self.select = select\n"
            "        self.announce = announce\n",
            encoding="utf-8",
        )
        (package / "demo/dependencies.lock.json").write_text(
            json.dumps({"schema_version": 1, "dependencies": []}, indent=2) + "\n",
            encoding="utf-8",
        )

    def save(self, package, data):
        (package / "reference.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    def validate(self, package, run_checks=False):
        return validator.validate_package(package, SCHEMA, run_checks=run_checks)

    def assertCode(self, result, code):
        self.assertIn(code, {error["code"] for error in result["errors"]}, result["errors"])


class RealPackageTests(ReferenceFixture):
    def test_real_package_metadata_trace_and_two_core_runs(self):
        result = self.validate(PACKAGE, run_checks=True)
        self.assertEqual([], result["errors"], result["errors"])
        self.assertIn(result["state"], ("pass", "pass_with_unavailable_optional_checks"))
        self.assertEqual([1, 2], [check["run"] for check in result["checks"]])
        self.assertTrue(all(check["state"] == "pass" for check in result["checks"]))
        self.assertEqual("820c35bab0e4a45577f0196d82b03aa8ed49991f2a802adfe2e2141e2588c4ce", sha(PACKAGE / "demo/fixture.json"))
        self.assertTrue(result["optional_checks"])
        for check in result["optional_checks"]:
            self.assertIn(check["state"], ("pass", "unavailable"))
            self.assertNotIn("ERR_INVALID_URL", check["output"])

    def test_installed_copied_skill_verify_uses_only_package_files(self):
        installed = self.temp / "installed/skill/references/executable/swiss-availability"
        installed.parent.mkdir(parents=True)
        shutil.copytree(PACKAGE, installed)
        output = self.temp / "installed-output"
        before = {path.relative_to(installed): sha(path) for path in installed.rglob("*") if path.is_file()}
        completed = subprocess.run(
            [sys.executable, "-B", str(installed / "verify"), "--output-root", str(output)],
            cwd=self.temp, capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(0, completed.returncode, completed.stderr)
        self.assertFalse((installed / "__pycache__").exists())
        after = {path.relative_to(installed): sha(path) for path in installed.rglob("*") if path.is_file()}
        self.assertEqual(before, after)
        report = json.loads(completed.stdout)
        self.assertEqual("pass", report["state"])
        self.assertEqual(2, report["runs"])
        self.assertEqual(4, len(report["checks"]))

    def test_complete_reports_discovered_ready_corpus_without_changing_index(self):
        reference_paths = sorted(EXECUTABLE.rglob("reference.json"))
        discovered_ids = set()
        declared_ready_ids = set()
        for reference_path in reference_paths:
            data = json.loads(reference_path.read_text(encoding="utf-8"))
            discovered_ids.add(data["id"])
            if data["status"] == "ready":
                declared_ready_ids.add(data["id"])
        self.assertTrue(INDEX.is_file())
        original_index = INDEX.read_bytes()
        report = validator.validate_root(EXECUTABLE, complete=True, exact_initial=True, run_checks=True)
        self.assertEqual("pass", report["state"])
        self.assertEqual("pass", report["coverage"]["state"])
        self.assertEqual("pass", report["initial_corpus"]["state"])
        self.assertEqual([], report["errors"])
        self.assertTrue(all(not item["errors"] for item in report["references"]))
        self.assertEqual(set(validator.INITIAL_IDS), discovered_ids)
        self.assertEqual(declared_ready_ids, set(discovered_ids))
        self.assertEqual(set(validator.INITIAL_IDS), set(report["coverage"]["ready_ids"]))
        self.assertEqual(len(declared_ready_ids), report["coverage"]["ready"])
        self.assertEqual({base: 2 for base in validator.BASES}, report["coverage"]["by_base"])
        self.assertEqual({"web": 4, "native-gui": 4, "static": 4}, report["coverage"]["by_medium"])
        self.assertEqual(set(validator.NATIVE_IDS), set(report["coverage"]["native_shell_headless_pairs"]))
        self.assertEqual([], report["coverage"]["errors"])
        self.assertEqual([], report["initial_corpus"]["errors"])
        self.assertEqual(original_index, INDEX.read_bytes(), "validation alone must not generate or rewrite INDEX.md")

    def test_complete_isolated_single_package_stays_incomplete_without_index(self):
        root = self.temp / "single-package-executable"
        root.mkdir()
        shutil.copytree(PACKAGE, root / "swiss-availability", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(EXECUTABLE / "schema.json", root / "schema.json")
        self.assertFalse((root / "INDEX.md").exists())
        real_index_before = INDEX.read_bytes()
        report = validator.validate_root(root, complete=True, run_checks=True)
        self.assertEqual("fail", report["state"])
        self.assertEqual("fail", report["coverage"]["state"])
        self.assertEqual(["swiss-availability"], report["coverage"]["ready_ids"])
        self.assertEqual(1, report["coverage"]["ready"])
        self.assertLess(report["coverage"]["ready"], 12)
        self.assertIn("invalid_ready_total", {error["code"] for error in report["coverage"]["errors"]})
        self.assertFalse((root / "INDEX.md").exists())
        self.assertEqual(real_index_before, INDEX.read_bytes())

    def test_index_writer_is_opt_in_and_outputs_only_temp_fixture(self):
        real_index_before = INDEX.read_bytes()
        root = self.temp / "executable"
        root.mkdir()
        shutil.copytree(PACKAGE, root / "swiss-availability", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(EXECUTABLE / "schema.json", root / "schema.json")
        report = validator.validate_root(root, run_checks=True)
        content = validator.generate_index(root, report["_internal_references"], write=False)
        self.assertIn("swiss-availability", content)
        self.assertFalse((root / "INDEX.md").exists())
        self.assertEqual(real_index_before, INDEX.read_bytes())
        validator.generate_index(root, report["_internal_references"], write=True)
        self.assertTrue((root / "INDEX.md").is_file())
        self.assertEqual(real_index_before, INDEX.read_bytes())
        (root / "INDEX.md").unlink()
        completed = validator.GroupExecutor(timing_report=self.temp / "cli-index-timing.jsonl").run(
            [sys.executable, "-B", str(VALIDATOR_PATH), "--root", str(root), "--generate-index"],
            capture_output=True, text=True, timeout=90, check=False, phase="cli-index",
        )
        self.assertEqual(0, completed.returncode, completed.stderr)
        self.assertTrue((root / "INDEX.md").is_file())
        self.assertEqual(real_index_before, INDEX.read_bytes())

    def test_cli_complete_corpus_pass_without_changing_index(self):
        real_index_before = INDEX.read_bytes()
        report_path = self.temp / "report.json"
        completed = validator.GroupExecutor(timing_report=self.temp / "cli-corpus-timing.jsonl").run(
            [sys.executable, "-B", str(VALIDATOR_PATH), "--root", str(EXECUTABLE), "--complete", "--initial-corpus", "--report", str(report_path)],
            capture_output=True, text=True, timeout=90, check=False, phase="cli-corpus",
        )
        self.assertEqual(0, completed.returncode, completed.stderr)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual("pass", report["state"])
        self.assertEqual("pass", report["coverage"]["state"])
        self.assertEqual("pass", report["initial_corpus"]["state"])
        self.assertEqual({base: 2 for base in validator.BASES}, report["coverage"]["by_base"])
        self.assertEqual({"web": 4, "native-gui": 4, "static": 4}, report["coverage"]["by_medium"])
        self.assertEqual(set(validator.INITIAL_IDS), set(report["coverage"]["ready_ids"]))
        self.assertEqual(set(validator.NATIVE_IDS), set(report["coverage"]["native_shell_headless_pairs"]))
        self.assertEqual(real_index_before, INDEX.read_bytes())

    def test_invalid_reference_documents_return_controlled_cli_failures(self):
        installed = self.temp / "installed CLI with spaces" / "skills/helix-design"
        shutil.copytree(ROOT / "skills/helix-design", installed, ignore=shutil.ignore_patterns("__pycache__"))
        script = installed / "scripts/validate_references.py"
        other_cwd = self.temp / "unrelated working directory"
        other_cwd.mkdir()
        shipped_index = INDEX.read_bytes()
        for name, payload, diagnostic in (
            ("malformed-json", b"{not json\n", "Expecting property name enclosed in double quotes: line 1 column 2"),
            ("invalid-utf8", b"{\xff}\n", "'utf-8' codec can't decode byte"),
        ):
            with self.subTest(name=name):
                root = self.temp / f"private {name} root with spaces"
                shutil.copytree(installed / "references/executable", root)
                (root / "INDEX.md").unlink()
                document = root / "swiss-availability/reference.json"
                pristine = (PACKAGE / "reference.json").read_bytes()
                self.assertEqual(pristine, document.read_bytes())
                document.write_bytes(payload)
                inputs = {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}
                report_path = self.temp / f"{name} report.json"
                completed = validator.GroupExecutor(timing_report=self.temp / f"{name} timing.jsonl").run(
                    [
                        sys.executable, "-B", str(script), "--root", str(root),
                        "--complete", "--initial-corpus", "--generate-index",
                        "--report", str(report_path),
                    ],
                    cwd=other_cwd, capture_output=True, text=True,
                    timeout=90, check=False, phase=f"document-{name}",
                )
                output = completed.stdout + completed.stderr
                self.assertNotEqual(0, completed.returncode, output)
                self.assertNotIn("Traceback", output, output)
                self.assertNotIn("JSONDecodeError", output, output)
                summary = json.loads(completed.stdout)
                self.assertEqual("fail", summary["state"])
                self.assertEqual(12, summary["references"])
                self.assertGreater(summary["errors"], 0)
                self.assertNotIn("ready", summary)
                report = json.loads(report_path.read_text(encoding="utf-8"))
                failed = next(item for item in report["references"] if item["reference_id"] == "swiss-availability")
                self.assertEqual("invalid", failed["status"])
                self.assertEqual("fail", failed["state"])
                self.assertEqual("fail", report["state"])
                self.assertEqual([], failed["checks"])
                error = next(item for item in failed["errors"] if item["code"] == "reference_document_invalid")
                self.assertIn("swiss-availability/reference.json", error["message"])
                self.assertIn(diagnostic, error["message"])
                self.assertFalse(list(root.rglob("INDEX.md")), output)
                self.assertEqual(inputs, {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()})
                self.assertEqual(pristine, (PACKAGE / "reference.json").read_bytes())
                self.assertEqual(shipped_index, INDEX.read_bytes())

    def test_json_document_boundaries_return_controlled_cli_failures(self):
        self._exercise_json_document_boundary_cases()

    def _exercise_json_document_boundary_cases(self):
        installed = self.temp / "installed boundary CLI with spaces" / "skills/helix-design"
        shutil.copytree(ROOT / "skills/helix-design", installed, ignore=shutil.ignore_patterns("__pycache__"))
        script = installed / "scripts/validate_references.py"
        other_cwd = self.temp / "unrelated boundary working directory"
        other_cwd.mkdir()
        shipped_index = INDEX.read_bytes()
        # The array case repeats the original full CLI repro. For the other cases,
        # --skip-run sets run_checks=False; it does not skip document/schema validation.
        # Reuse one real corpus root instead of copying it for every JSON type.
        root = self.temp / "private invalid document root with spaces"
        shutil.copytree(installed / "references/executable", root)
        (root / "INDEX.md").unlink()
        document = root / "swiss-availability/reference.json"
        pristine = document.read_bytes()
        self.assertFalse((root / "INDEX.md").exists())
        for name, payload, expected_type, skip_run in (
            ("array", b'["valid decoded array"]\n', "array", False),
            ("empty-array", b"[]\n", "array", True),
            ("null", b"null\n", "null", True),
            ("boolean", b"true\n", "boolean", True),
            ("integer", b"42\n", "integer", True),
            ("float", b"1.5\n", "number", True),
            ("string", b'"valid decoded string"\n', "string", True),
            ("empty-object", b"{}\n", None, True),
        ):
            with self.subTest(name=name):
                self.assertEqual(pristine, document.read_bytes())
                document.write_bytes(payload)
                try:
                    inputs = {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}
                    report_path = self.temp / f"{name} boundary report.json"
                    command = [
                        sys.executable, "-B", str(script), "--root", str(root),
                        "--complete", "--initial-corpus", "--generate-index",
                        "--report", str(report_path),
                    ]
                    if skip_run:
                        command.append("--skip-run")
                    completed = validator.GroupExecutor(timing_report=self.temp / f"{name} boundary timing.jsonl").run(
                        command, cwd=other_cwd, capture_output=True, text=True,
                        timeout=90, check=False, phase=f"document-{name}",
                    )
                    output = completed.stdout + completed.stderr
                    self.assertEqual(1, completed.returncode, output)
                    self.assertNotIn("Traceback", output, output)
                    self.assertNotIn("AttributeError", output, output)
                    summary = json.loads(completed.stdout)
                    self.assertEqual("fail", summary["state"])
                    self.assertEqual(12, summary["references"])
                    self.assertGreater(summary["errors"], 0)
                    self.assertNotIn("ready", summary)
                    report = json.loads(report_path.read_text(encoding="utf-8"))
                    self.assertEqual("fail", report["state"])
                    failed = next(item for item in report["references"] if item["reference_id"] == "swiss-availability")
                    self.assertEqual("fail", failed["state"])
                    self.assertEqual([], failed["checks"])
                    self.assertEqual([], failed["optional_checks"])
                    codes = {item["code"] for item in failed["errors"]}
                    if expected_type is not None:
                        self.assertEqual("invalid", failed["status"])
                        self.assertEqual({"reference_document_invalid"}, codes)
                        error = failed["errors"][0]
                        self.assertIn("swiss-availability/reference.json", error["message"])
                        self.assertTrue(
                            error["message"].endswith(f": expected JSON object, got {expected_type}"),
                            error["message"],
                        )
                    else:
                        self.assertNotIn("status", failed)
                        self.assertIn("schema_required", codes)
                        self.assertNotIn("reference_document_invalid", codes)
                        paths = {item["path"] for item in failed["errors"]}
                        self.assertIn("$.id", paths)
                        self.assertIn("$.medium", paths)
                    self.assertFalse(list(root.rglob("INDEX.md")), output)
                    self.assertEqual(inputs, {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()})
                    self.assertEqual(pristine, (PACKAGE / "reference.json").read_bytes())
                    self.assertEqual(shipped_index, INDEX.read_bytes())
                finally:
                    document.write_bytes(pristine)

    def test_timeout_restoration_does_not_cascade_boundary_cases(self):
        """An intentional timeout stays an error, without seven stale-fixture cascades."""
        original_run = validator.GroupExecutor.run
        phases = []
        marker = "deliberate T500 timeout for fixture-restoration regression"

        def fail_first_boundary_command(group_executor, command, **kwargs):
            phase = kwargs["phase"]
            if phase.startswith("document-"):
                phases.append(phase)
                if len(phases) == 1:
                    error = subprocess.TimeoutExpired(command, kwargs["timeout"])
                    error.add_note(marker)
                    raise error
            return original_run(group_executor, command, **kwargs)

        isolated_result = unittest.TestResult()
        isolated_case = type(self)("_exercise_json_document_boundary_cases")
        with mock.patch.object(validator.GroupExecutor, "run", fail_first_boundary_command):
            isolated_case.run(isolated_result)

        self.assertEqual(1, len(isolated_result.errors), isolated_result.errors)
        self.assertFalse(isolated_result.failures, isolated_result.failures)
        error_text = isolated_result.errors[0][1]
        self.assertIn("TimeoutExpired", error_text)
        self.assertIn(marker, error_text)
        self.assertEqual(
            [
                "document-array", "document-empty-array", "document-null",
                "document-boolean", "document-integer", "document-float",
                "document-string", "document-empty-object",
            ],
            phases,
            error_text,
        )


class ReferenceIndexTests(unittest.TestCase):
    def setUp(self):
        self.references = []
        for reference_path in sorted(EXECUTABLE.rglob("reference.json")):
            data = json.loads(reference_path.read_text(encoding="utf-8"))
            package = reference_path.parent.relative_to(EXECUTABLE).as_posix()
            self.references.append((data, package))
        self.index_text = INDEX.read_text(encoding="utf-8")

    def assert_generated_row(self, data, package, content):
        entrypoint = data["demo"]["entrypoint"]
        problems = ", ".join(data["design_problems"])
        route = data["route"]["when"].replace("|", "\\|")
        expected = (
            f"| `{data['id']}` | {data['atlas_base']} | {data['medium']} | {problems} | {route} | "
            f"[{entrypoint}]({package}/{entrypoint}) | {data['verification']['check_id']} |"
        )
        self.assertIn(expected, content, data["id"])

    def assert_navigation_card(self, data, package):
        heading = f"### `{data['id']}` — {data['title']}"
        self.assertIn(heading, self.index_text)
        card = self.index_text.split(heading, 1)[1].split("\n### `", 1)[0].split("\n## ", 1)[0]
        self.assertIn(f"[reference metadata]({package}/reference.json)", card)
        self.assertIn(f"[DEMO.md]({package}/DEMO.md)", card)
        fixture = data["demo"]["fixture_path"]
        self.assertIn(f"[fixture]({package}/{fixture})", card)
        self.assertIn(data["route"]["not_when"][-1], card)
        for record in data["terminology"]:
            self.assertIn(f"`{record['term']}`", card)
            self.assertTrue(record["observable_implementation"])
            self.assertTrue(record["verification"])
            for evidence_id in record["evidence_ids"]:
                self.assertIn(f"`{evidence_id}`", card, f"{data['id']}: {record['term']}: {evidence_id}")
        self.assertIn("observable_implementation", card)
        self.assertIn("verification", card)

    @staticmethod
    def anchors(document):
        counts = {}
        result = set()
        text = document.read_text(encoding="utf-8")
        for heading in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.MULTILINE):
            base = re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
            count = counts.get(base, 0)
            counts[base] = count + 1
            result.add(base if count == 0 else f"{base}-{count}")
        return result

    def assert_markdown_links_resolve(self, document):
        text = document.read_text(encoding="utf-8")
        for match in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", text):
            target = match.group(1).strip()
            self.assertTrue(target, str(document))
            target = target.split(maxsplit=1)[0].strip("<>")
            if target.startswith("#") or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target):
                if target.startswith("#"):
                    self.assertIn(target[1:], self.anchors(document), str(document))
                continue
            path_text, separator, anchor = target.partition("#")
            resolved = (document.parent / unquote(path_text)).resolve()
            self.assertTrue(resolved.exists(), f"broken link in {document}: {target}")
            if separator and anchor and resolved.is_file() and resolved.suffix == ".md":
                self.assertIn(anchor, self.anchors(resolved), f"broken anchor in {document}: {target}")

    def test_shipped_index_is_complete_problem_led_and_installable(self):
        self.assertTrue(INDEX.is_file())
        self.assertEqual(set(validator.INITIAL_IDS), {data["id"] for data, _ in self.references})
        self.assertEqual(12, len(self.references))
        for data, package in self.references:
            self.assert_generated_row(data, package, self.index_text)
            self.assert_navigation_card(data, package)
            for alternative in data["alternatives"]:
                self.assertIn(f"`{alternative['alternative_id']}`", self.index_text)
                self.assertIn(alternative["comparison_question"], self.index_text)
                alternative_link = f"[{alternative['entrypoint']}]({package}/{alternative['entrypoint']})"
                self.assertIn(alternative_link, self.index_text)
        for route in ("[Web](#web)", "[Native GUI](#native-gui)", "[Static](#static)"):
            self.assertIn(route, self.index_text)
        for approved_term in ("referencia ejecutable", "familia insignia", "puerta final"):
            self.assertIn(approved_term, self.index_text)
        known_evidence_ids = {
            evidence["evidence_id"] for data, _ in self.references for evidence in data["evidence"]
        }
        for cited_evidence_id in set(re.findall(r"`ev-[a-z0-9-]+`", self.index_text)):
            self.assertIn(cited_evidence_id.strip("`"), known_evidence_ids)
        for field in ("observable_implementation", "verification", "route.design_problem", "route.medium"):
            self.assertIn(field, self.index_text)
        for document in (
            ROOT / "skills/helix-design/SKILL.md",
            ROOT / "skills/helix-design/references/workflow.md",
            ROOT / "skills/helix-design/references/examples.md",
            INDEX,
        ):
            self.assert_markdown_links_resolve(document)
        workflow = (ROOT / "skills/helix-design/references/workflow.md").read_text(encoding="utf-8")
        for field in (
            "route.design_problem", "route.medium", "selected and rejected reference IDs",
            "inspected `evidence`", "`observations`", "`decisions`",
            "`same_content_alternatives`", "`render_critiques`", "`verification`",
        ):
            self.assertIn(field, workflow)
        examples = (ROOT / "skills/helix-design/references/examples.md").read_text(encoding="utf-8")
        for reference_path in ("swiss-availability", "craft-restraint/craft-annotation", "swiss-measure"):
            reference_id = reference_path.rsplit("/", 1)[-1]
            self.assertIn(f"[`{reference_id}`](executable/{reference_path}/DEMO.md)", examples)

    def test_explicit_generation_rebuilds_twelve_rows_only_in_private_installed_copy(self):
        with tempfile.TemporaryDirectory(prefix="design-index-private-") as temporary:
            scratch = Path(temporary)
            archive_path = scratch / "helix-design archive.tar"
            # The authored index is untracked until this task commits. Add that
            # real file to the archive rather than seeding it after extraction.
            # Once tracked, HEAD already supplies exactly the committed bytes.
            archive_command = ["git", "archive", "--format=tar", "--output", str(archive_path)]
            if subprocess.run(
                ["git", "cat-file", "-e", "HEAD:skills/helix-design/references/executable/INDEX.md"],
                cwd=ROOT, capture_output=True, timeout=15, check=False,
            ).returncode:
                # --add-file uses the basename. The positional prefixes give it
                # the installed-kit path without affecting the HEAD subtree.
                archive_command.extend([
                    f"--prefix={EXECUTABLE.relative_to(ROOT).as_posix()}/",
                    f"--add-file={INDEX}", "--prefix=",
                ])
            # Include the working-tree validator too: before commit, HEAD alone
            # would make this positive test exercise the old implementation.
            archive_command.extend([
                f"--prefix={VALIDATOR_PATH.relative_to(ROOT).parent.as_posix()}/",
                f"--add-file={VALIDATOR_PATH}", "--prefix=",
            ])
            archive_command.extend(["HEAD", "--", "skills/helix-design"])
            archived = subprocess.run(
                archive_command, cwd=ROOT, capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertEqual(0, archived.returncode, archived.stderr)
            installed = scratch / "private installed kit with spaces"
            installed.mkdir()
            with tarfile.open(archive_path) as archive:
                archive.extractall(installed)
            private_index = installed / "skills/helix-design/references/executable/INDEX.md"
            original_index = INDEX.read_bytes()
            archived_index_path = installed / INDEX.relative_to(ROOT)
            self.assertTrue(archived_index_path.is_file(), "git archive must include the authored index")
            self.assertEqual(private_index, archived_index_path)
            archived_index = archived_index_path.read_bytes()
            self.assertEqual(original_index, archived_index)
            private_validator = installed / "skills/helix-design/scripts/validate_references.py"
            self.assertEqual(VALIDATOR_PATH.read_bytes(), private_validator.read_bytes())
            private_root = installed / "skills/helix-design/references/executable"
            # Generate the expected table through the ordinary runtime path. The
            # shipped INDEX additionally contains authored routing cards and is
            # intentionally not equal to renderer output.
            expected_report = validator.validate_root(private_root, run_checks=True)
            self.assertEqual("pass", expected_report["state"])
            self.assertEqual(12, len(expected_report["references"]))
            self.assertEqual(24, sum(len(item["checks"]) for item in expected_report["references"]))
            self.assertTrue(
                all(
                    check["state"] == "pass"
                    for item in expected_report["references"]
                    for check in item["checks"]
                )
            )
            expected_optional_states = [
                (item["reference_id"], [check["state"] for check in item["optional_checks"]])
                for item in expected_report["references"]
            ]
            validator.generate_index(private_root, expected_report["_internal_references"], write=True)
            expected_index = private_index.read_bytes()
            private_report = scratch / "private index report.json"
            unrelated_cwd = scratch / "unrelated working directory"
            unrelated_cwd.mkdir()
            private_index.unlink()
            self.assertFalse(private_index.exists())
            try:
                completed = validator.GroupExecutor(timing_report=scratch / "private-index-timing.jsonl").run(
                    [
                        sys.executable, "-B", str(private_validator), "--root", str(private_root),
                        "--generate-index", "--report", str(private_report),
                    ],
                    cwd=unrelated_cwd, capture_output=True, text=True, timeout=90, check=False,
                    phase="private-installed-index-generation",
                )
                self.assertTrue(private_index.is_file(), completed.stdout + completed.stderr)
                generated = private_index.read_text(encoding="utf-8")
                self.assertEqual(expected_index, private_index.read_bytes())
                generation_report = json.loads(private_report.read_text(encoding="utf-8"))
                self.assertEqual(
                    expected_optional_states,
                    [
                        (item["reference_id"], [check["state"] for check in item["optional_checks"]])
                        for item in generation_report["references"]
                    ],
                )
                self.assertTrue(
                    all(
                        check["state"] == "pass"
                        for item in generation_report["references"]
                        for check in item["checks"]
                    )
                )
                self.assert_markdown_links_resolve(private_index)
                # Coverage gating is a separate normal validation; generation above
                # validates discovered packages without deriving --complete coverage.
                coverage = validator.GroupExecutor(timing_report=scratch / "private-corpus-timing.jsonl").run(
                    [
                        sys.executable, "-B", str(private_validator), "--root", str(private_root),
                        "--complete", "--initial-corpus", "--report", str(private_report),
                    ],
                    cwd=unrelated_cwd, capture_output=True, text=True, timeout=90, check=False,
                    phase="private-installed-complete-corpus",
                )
                self.assertEqual(generated, private_index.read_text(encoding="utf-8"))
            finally:
                # Erase/regenerate/restore never targets the shared checkout.
                private_index.write_bytes(archived_index)
            self.assertEqual(original_index, INDEX.read_bytes())
            self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
            self.assertEqual(archived_index, private_index.read_bytes())
            # Prove restoration from the archived bytes alone, ensuring that a
            # failed remove/re-extract still restores the index in that private kit.
            archived_copy = scratch / "restored archive index.md"
            shutil.copy2(archived_index_path, archived_copy)
            private_index.unlink()
            try:
                shutil.copy2(archived_copy, private_index)
                self.assertEqual(archived_copy.read_bytes(), private_index.read_bytes())
                restored = private_index.read_text(encoding="utf-8")
                for data, _ in self.references:
                    for alternative in data["alternatives"]:
                        self.assertIn(f"`{alternative['alternative_id']}`", restored)
            finally:
                private_index.write_bytes(archived_copy.read_bytes())
            summary = json.loads(completed.stdout.splitlines()[-1])
            self.assertEqual({"state": "pass", "references": 12, "errors": 0}, {
                key: summary[key] for key in ("state", "references", "errors")
            })
            for data, package in self.references:
                self.assert_generated_row(data, package, generated)
            self.assertEqual(0, coverage.returncode, coverage.stdout + coverage.stderr)
            complete_summary = json.loads(coverage.stdout.splitlines()[-1])
            self.assertEqual({"state": "pass", "coverage": "pass", "ready": 12}, {
                key: complete_summary[key] for key in ("state", "coverage", "ready")
            })
            report = json.loads(private_report.read_text(encoding="utf-8"))
            self.assertEqual("pass", report["initial_corpus"]["state"])
            self.assertEqual("pass", report["coverage"]["state"])
            self.assertEqual(12, report["coverage"]["ready"])
            self.assertEqual(set(validator.INITIAL_IDS), set(report["coverage"]["ready_ids"]))
            self.assertEqual({base: 2 for base in validator.BASES}, report["coverage"]["by_base"])
            self.assertEqual({"web": 4, "native-gui": 4, "static": 4}, report["coverage"]["by_medium"])


class NegativePackageTests(ReferenceFixture):
    def test_schema_required_metadata_dates_and_unknown_properties(self):
        package, data = self.copy_package()
        del data["provenance"]["research_chain"]
        data["sources"][0]["accessed_at"] = "yesterday"
        data["unexpected"] = True
        self.save(package, data)
        result = self.validate(package)
        self.assertCode(result, "schema_required")
        self.assertCode(result, "schema_datetime")
        self.assertCode(result, "schema_additional_property")

    def test_evidence_upgrade_requires_observation_fields(self):
        package, data = self.copy_package()
        record = next(item for item in data["evidence"] if item["evidence_id"] == "ev-local-core-observed")
        record["artifact_sha256"] = None
        self.save(package, data)
        self.assertCode(self.validate(package), "evidence_upgrade_missing_fields")

    def test_source_only_observation_cannot_upgrade_to_render(self):
        package, data = self.copy_package()
        record = next(item for item in data["evidence"] if item["evidence_id"] == "ev-local-core-observed")
        record["observation_scope"] = "source"
        record["claim"] = "Rendered pixels are verified from source alone."
        self.save(package, data)
        self.assertCode(self.validate(package), "evidence_scope_upgrade")

    def test_missing_observed_support_fails_choices(self):
        package, data = self.copy_package()
        for choice in data["observed_choices"]:
            choice["evidence_ids"] = ["ev-apg-grid-published"]
        self.save(package, data)
        self.assertCode(self.validate(package), "observed_choice_missing_observation")

    def test_unresolved_cannot_be_promoted_to_ready(self):
        package, data = self.copy_package()
        data["unknowns"][0]["blocks_ready"] = True
        self.save(package, data)
        self.assertCode(self.validate(package), "unresolved_promoted_to_ready")

    def test_provenance_and_license_gaps(self):
        package, data = self.copy_package()
        data["provenance"]["local_evidence"][0]["sha256"] = "0" * 64
        data["license_reuse"]["demo_reuse_status"] = "license-compatible"
        data["license_reuse"]["components"][0]["origin"] = "Reused third-party source"
        data["license_reuse"]["components"][0]["license_expression"] = None
        self.save(package, data)
        result = self.validate(package)
        self.assertCode(result, "provenance_hash_mismatch")
        self.assertCode(result, "license_expression_missing")

    def test_blocked_ready_license_fails(self):
        package, data = self.copy_package()
        data["license_reuse"]["source_reuse_status"] = "blocked"
        self.save(package, data)
        self.assertCode(self.validate(package), "license_blocked")

    def test_wrong_base_and_medium(self):
        package, data = self.copy_package()
        data["atlas_base"] = "minimalist"
        data["medium"] = "poster"
        self.save(package, data)
        self.assertCode(self.validate(package), "schema_enum")

    def test_duplicate_evidence_and_source_ids_are_case_insensitive(self):
        package, data = self.copy_package()
        data["evidence"][1]["evidence_id"] = data["evidence"][0]["evidence_id"].upper()
        self.save(package, data)
        result = self.validate(package)
        self.assertCode(result, "schema_pattern")
        self.assertCode(result, "duplicate_id")

    def test_remote_entrypoint_and_remote_runtime_asset(self):
        package, data = self.copy_package()
        data["demo"]["entrypoint"] = "https://example.invalid/demo.html"
        self.save(package, data)
        self.assertCode(self.validate(package), "remote_path")
        package, data = self.copy_package()
        (package / "demo/browser.js").write_text("fetch('https://example.invalid/asset.js')\n", encoding="utf-8")
        self.save(package, data)
        self.assertCode(self.validate(package), "remote_asset_or_network_call")

    def test_path_traversal_and_symlink_escape(self):
        package, data = self.copy_package()
        outside = self.temp / "outside.html"
        outside.write_text("outside", encoding="utf-8")
        data["demo"]["entrypoint"] = "../outside.html"
        self.save(package, data)
        self.assertCode(self.validate(package), "path_traversal")
        package, data = self.copy_package()
        (package / "demo/escape.html").symlink_to(outside)
        data["demo"]["entrypoint"] = "demo/escape.html"
        self.save(package, data)
        self.assertCode(self.validate(package), "path_symlink_escape")

    def test_broken_markdown_link(self):
        package, data = self.copy_package()
        (package / "DEMO.md").write_text("[missing](does-not-exist.html)\n", encoding="utf-8")
        self.save(package, data)
        self.assertCode(self.validate(package), "path_missing")

    def test_missing_alternative_and_same_content_hash_mismatch(self):
        package, data = self.copy_package()
        data["alternatives"] = []
        self.save(package, data)
        result = self.validate(package)
        self.assertCode(result, "schema_min_items")
        self.assertCode(result, "alternative_missing")
        package, data = self.copy_package()
        data["alternatives"][0]["content_fixture_sha256"] = "0" * 64
        self.save(package, data)
        self.assertCode(self.validate(package), "content_fixture_hash_mismatch")

    def test_color_swap_is_not_structural_alternative(self):
        package, data = self.copy_package()
        data["alternatives"][0]["structural_delta"] = "Color swap."
        self.save(package, data)
        self.assertCode(self.validate(package), "color_only_alternative")

    def test_absent_expected_artifact(self):
        package, data = self.copy_package()
        (package / "expected/primary.json").unlink()
        self.save(package, data)
        self.assertCode(self.validate(package), "path_missing")

    def test_nondeterministic_required_output_fails(self):
        package, data = self.copy_package()
        (package / "verify").write_text(
            "#!/usr/bin/env python3\n"
            "import sys,time\n"
            "from pathlib import Path\n"
            "p=Path(sys.argv[-1])\n"
            "p.mkdir(parents=True,exist_ok=True)\n"
            "(p/'changing.txt').write_text(str(time.time_ns()))\n",
            encoding="utf-8",
        )
        result = self.validate(package, run_checks=True)
        self.assertCode(result, "nondeterministic_output")
        self.assertEqual("fail", result["state"])

    def test_required_verification_cannot_write_its_working_package(self):
        package, data = self.copy_package()
        (package / "verify").write_text(
            "#!/usr/bin/env python3\n"
            "from pathlib import Path\n"
            "import sys\n"
            "with Path('reference.json').open('a') as stream:\n"
            "    stream.write('\\n')\n"
            "p=Path(sys.argv[-1]); p.mkdir(parents=True,exist_ok=True)\n"
            "(p/'unchanged.txt').write_text('same')\n",
            encoding="utf-8",
        )
        original = (package / "reference.json").read_bytes()
        result = self.validate(package, run_checks=True)
        self.assertCode(result, "undeclared_package_write")
        self.assertEqual("fail", result["state"])
        self.assertEqual(original, (package / "reference.json").read_bytes())

    def test_optional_false_pass_flag_and_exit_zero_runtime_error(self):
        package, data = self.copy_package()
        data["optional_checks"] = [{
            "check_id": "optional-false-pass", "runtime": "synthetic",
            "probe_argv": ["python3", "-c", "pass"],
            "command_argv": ["python3", "-c", "print('pass')"],
            "expected_artifact_ids": [], "fallback_check_id": "verify-swiss-availability",
            "unavailable_is_not_pass": False,
        }]
        self.save(package, data)
        self.assertCode(self.validate(package), "schema_const")
        package, data = self.copy_package()
        data["optional_checks"] = [{
            "check_id": "optional-load-failure", "runtime": "synthetic",
            "probe_argv": ["python3", "-c", "pass"],
            "command_argv": ["python3", "-c", "print('Page load failed: net::ERR_INVALID_URL')"],
            "expected_artifact_ids": [], "fallback_check_id": "verify-swiss-availability",
            "unavailable_is_not_pass": True,
        }]
        self.save(package, data)
        result = self.validate(package, run_checks=True)
        self.assertEqual("fail", result["state"])
        self.assertCode(result, "optional_check_failed")

    def test_undeclared_outbound_network_attempt_fails_before_execution(self):
        package, data = self.copy_package()
        (package / "demo/network_probe.py").write_text(
            "import socket\nsocket.create_connection(('192.0.2.1', 80))\n", encoding="utf-8"
        )
        completed = self.validate(package, run_checks=True)
        self.assertCode(completed, "remote_asset_or_network_call")
        self.assertEqual([], completed["checks"])

    def test_route_links_are_resolved_and_not_contradictory(self):
        root = self.temp / "executable"
        root.mkdir()
        package, data = self.copy_package()
        shutil.move(str(package), root / "swiss-availability")
        package = root / "swiss-availability"
        data["route"]["complements"] = ["not-a-package"]
        data["route"]["conflicts"] = ["not-a-package"]
        self.save(package, data)
        SchemaFile = root / "schema.json"
        shutil.copy2(EXECUTABLE / "schema.json", SchemaFile)
        report = validator.validate_root(root, run_checks=False)
        codes = {error["code"] for error in report["errors"]}
        self.assertIn("route_reference_missing", codes)
        self.assertIn("route_contradiction", codes)


class ProcessLifecycleTests(ReferenceFixture):
    def assert_group_dead(self, pgid, events):
        self.assertEqual(pgid, events[0]["pgid"])
        self.assertEqual(pgid, events[0]["sid"])
        self.assertTrue(events, events)
        self.assertEqual("reaped", events[-1]["event"])
        self.assertEqual([], validator.GroupExecutor.live_members(pgid))
        self.assertEqual([], events[-1]["members"], events)
        return events[-1]

    def run_sleeping_tree(self, directory, fallback):
        auth = directory / "private-auth-token"
        marker = directory / "grandchild-ready.json"
        child = (
            "import json,os,pathlib,signal,sys,time;"
            + ("signal.signal(signal.SIGTERM,signal.SIG_IGN);" if fallback else "")
            + "pathlib.Path(sys.argv[1]).write_text(json.dumps({'pid':os.getpid(),'pgid':os.getpgid(0),'sid':os.getsid(0)}));time.sleep(600)"
        )
        parent = (
            "import pathlib,signal,subprocess,sys,time;"
            "pathlib.Path(sys.argv[1]).write_text('private-test-token');"
            + ("signal.signal(signal.SIGTERM,signal.SIG_IGN);" if fallback else "")
            + "subprocess.Popen([sys.executable,'-B','-c',sys.argv[3],sys.argv[2]]);time.sleep(600)"
        )
        events = []
        def observer(event):
            events.append(event)
            if event["event"] != "started":
                return
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                try:
                    if json.loads(marker.read_text(encoding="utf-8")):
                        return
                except (FileNotFoundError, json.JSONDecodeError):
                    time.sleep(0.01)
            raise RuntimeError("real grandchild did not reach readiness within 4 seconds")
        with self.assertRaises(subprocess.TimeoutExpired):
            validator.GroupExecutor(cleanup_timeout=0.1, timing_report=directory / "timing.jsonl").run([
                sys.executable, "-B", "-c", parent, str(auth), str(marker), child,
            ], timeout=.35, cwd=directory, capture_output=True, text=True,
                observer=observer, phase="child-grandchild-kill" if fallback else "child-grandchild-timeout")
        reaped = self.assert_group_dead(events[0]["pgid"], events)
        grandchild = json.loads(marker.read_text(encoding="utf-8"))
        members = {item["pid"] for event in events for item in event.get("members", [])}
        self.assertIn(grandchild["pid"], members)
        self.assertNotEqual(events[0]["pid"], grandchild["pid"])
        self.assertEqual(events[0]["pid"], grandchild["pgid"])
        self.assertEqual(events[0]["sid"], grandchild["sid"])
        self.assertTrue(auth.is_file())
        return reaped, grandchild, auth

    def test_group_executor_matches_completedprocess_and_input_bytes(self):
        with tempfile.TemporaryDirectory(prefix="reference-normal-execution-") as temp_name:
            directory = Path(temp_name)
            timing = directory / "timing.jsonl"
            before = sha(VALIDATOR_PATH)
            with tempfile.TemporaryDirectory(prefix="reference-output-") as output:
                completed = validator.GroupExecutor(timing_report=timing).run([
                    sys.executable, "-B", "-c", "print('quick-normal-exit')",
                ], timeout=10, cwd=output, capture_output=True, text=True, check=True,
                    phase="normal-output-test")
            self.assertIsInstance(completed, subprocess.CompletedProcess)
            self.assertEqual(0, completed.returncode)
            self.assertEqual("quick-normal-exit\n", completed.stdout)
            self.assertEqual("", completed.stderr)
            self.assertEqual(before, sha(VALIDATOR_PATH))
            timing_lines = [json.loads(line) for line in timing.read_text(encoding="utf-8").splitlines()]
            self.assertEqual("normal-output-test", timing_lines[0]["phase"])
            self.assertTrue(all(item["seconds"] >= 0 for item in timing_lines))

    def test_timeout_reaps_child_and_grandchild_before_temp_cleanup(self):
        with tempfile.TemporaryDirectory(prefix="reference-timeout-normal-term-") as temp_name:
            directory = Path(temp_name)
            reaped, grandchild, auth = self.run_sleeping_tree(directory, fallback=False)
            self.assertIn("SIGTERM", reaped["signals"])
        self.assertFalse(directory.exists(), "temporal directory/auth remained after bounded group reap")
        self.assertFalse(auth.exists())

    def test_sigterm_ignoring_child_falls_back_to_bounded_sigkill(self):
        with tempfile.TemporaryDirectory(prefix="reference-timeout-kill-fallback-") as temp_name:
            directory = Path(temp_name)
            reaped, grandchild, auth = self.run_sleeping_tree(directory, fallback=True)
            self.assertEqual(["SIGTERM", "SIGKILL"], reaped["signals"])
        self.assertFalse(directory.exists())
        self.assertFalse(auth.exists())


class OptionalRuntimeTests(ReferenceFixture):
    def optional_result(self, check_id):
        package, data = self.copy_package()
        probe = [sys.executable, "-c", "probe"]
        command = [sys.executable, "-c", "print('optional command output')"]
        data["optional_checks"] = [{
            "check_id": check_id, "runtime": "synthetic",
            "probe_argv": probe, "command_argv": command,
            "expected_artifact_ids": [], "fallback_check_id": "verify-swiss-availability",
            "unavailable_is_not_pass": True,
        }]
        result = {
            "data": data, "state": "pass", "errors": [], "optional_checks": [],
            "checks": [
                {"check_id": data["verification"]["check_id"], "run": run, "state": "pass"}
                for run in (1, 2)
            ],
        }
        return package, result, probe, command, validator._snapshot(package)

    def assert_source_unchanged(self, package, before):
        self.assertEqual(before, validator._snapshot(package))

    def test_post_probe_command_timeout_is_a_real_optional_failure(self):
        package, result, probe, command, before = self.optional_result("optional-command-timeout")
        with mock.patch.object(validator, "_run_group_command", side_effect=[
            subprocess.CompletedProcess(probe, 0, stdout="probe ready", stderr=""),
            subprocess.TimeoutExpired(command, 45),
        ]) as run:
            validator.probe_optional_checks(result, package)
        self.assertEqual("fail", result["state"], result)
        self.assertNotIn(result["state"], ("pass", "pass_with_unavailable_optional_checks"))
        self.assertEqual(2, run.call_count)
        self.assertEqual(probe, run.call_args_list[0].args[0])
        self.assertEqual(command, run.call_args_list[1].args[0])
        self.assertEqual(45, run.call_args_list[1].kwargs["timeout"])
        check = result["optional_checks"][0]
        self.assertEqual("fail", check["state"])
        self.assertEqual(command, check["command_argv"])
        self.assertEqual(probe, check["probe_argv"])
        self.assertNotEqual(check["command_argv"], check["probe_argv"])
        self.assertIsNone(check["exit_code"])
        self.assertTrue(check["timeout"])
        self.assertTrue(check["unavailable_is_not_pass"])
        self.assertIn("timed out after 45 seconds", check["output"])
        self.assertIn("probe ready", check["probe_output"])
        self.assertCode(result, "optional_check_failed")
        self.assertEqual(1, len(result["errors"]))
        self.assertTrue(all(item["state"] == "pass" for item in result["checks"]))
        self.assert_source_unchanged(package, before)

    def test_unavailable_probe_never_invokes_the_optional_command(self):
        scenarios = {
            "nonzero_without_display": subprocess.CompletedProcess(
                [sys.executable, "-c", "probe"], 1, stdout="", stderr="DISPLAY is not set"
            ),
            "missing_runtime": FileNotFoundError(2, "No such file or directory"),
            "probe_timeout": subprocess.TimeoutExpired([sys.executable, "-c", "probe"], 15),
        }
        for name, probe_result in scenarios.items():
            with self.subTest(name=name):
                package, result, probe, command, before = self.optional_result(f"optional-{name.replace('_', '-')}")
                with mock.patch.object(validator, "_run_group_command", side_effect=[probe_result]) as run:
                    validator.probe_optional_checks(result, package)
                self.assertEqual("pass_with_unavailable_optional_checks", result["state"], result)
                self.assertEqual([], result["errors"])
                self.assertEqual(1, run.call_count)
                self.assertEqual(probe, run.call_args.args[0])
                check = result["optional_checks"][0]
                self.assertEqual("unavailable", check["state"])
                self.assertEqual(probe, check["probe_argv"])
                self.assertNotEqual(probe, check["command_argv"])
                if name == "nonzero_without_display":
                    self.assertEqual(1, check["exit_code"])
                else:
                    self.assertIsNone(check["exit_code"])
                self.assertTrue(check["unavailable_is_not_pass"])
                self.assert_source_unchanged(package, before)

    def test_post_probe_command_oserror_is_not_runtime_unavailability(self):
        package, result, probe, command, before = self.optional_result("optional-command-oserror")
        with mock.patch.object(validator, "_run_group_command", side_effect=[
            subprocess.CompletedProcess(probe, 0, stdout="probe ready", stderr=""),
            OSError("optional command launch denied"),
        ]) as run:
            validator.probe_optional_checks(result, package)
        self.assertEqual("fail", result["state"], result)
        self.assertEqual(2, run.call_count)
        check = result["optional_checks"][0]
        self.assertEqual("fail", check["state"])
        self.assertEqual(command, check["command_argv"])
        self.assertEqual(probe, check["probe_argv"])
        self.assertIsNone(check["exit_code"])
        self.assertIn("optional command launch denied", check["output"])
        self.assertCode(result, "optional_check_failed")
        self.assert_source_unchanged(package, before)

    def test_successful_probe_and_command_pass(self):
        package, result, probe, command, before = self.optional_result("optional-command-pass")
        with mock.patch.object(validator, "_run_group_command", side_effect=[
            subprocess.CompletedProcess(probe, 0, stdout="probe ready", stderr=""),
            subprocess.CompletedProcess(command, 0, stdout="optional command passed", stderr=""),
        ]) as run:
            validator.probe_optional_checks(result, package)
        self.assertEqual("pass", result["state"], result)
        self.assertEqual([], result["errors"])
        self.assertEqual(2, run.call_count)
        check = result["optional_checks"][0]
        self.assertEqual("pass", check["state"])
        self.assertEqual(0, check["exit_code"])
        self.assertEqual(command, check["command_argv"])
        self.assertEqual(probe, check["probe_argv"])
        self.assertIn("optional command passed", check["output"])
        self.assertTrue(check["unavailable_is_not_pass"])
        self.assert_source_unchanged(package, before)
    def test_exit_zero_unavailable_json_after_successful_probe_fails(self):
        package, result, probe, command, before = self.optional_result("optional-structured-unavailable")
        data = result["data"]
        failure = {"state": "unavailable", "reason": "synthetic failed function after available probe"}
        data["optional_checks"][0]["probe_argv"] = [sys.executable, "-B", "-c", "print('runtime-present-not-a-ui-pass')"]
        data["optional_checks"][0]["command_argv"] = [sys.executable, "-B", "-c", "import json; print(json.dumps(" + repr(failure) + "))"]
        validator.probe_optional_checks(result, package)
        self.assertEqual("fail", result["state"])
        self.assertCode(result, "optional_check_failed")
        check = result["optional_checks"][0]
        self.assertEqual("fail", check["state"])
        self.assertEqual(0, check["exit_code"])
        self.assertIn("unavailable", check["output"])
        self.assertIn("runtime-present-not-a-ui-pass", check["probe_output"])
        self.assert_source_unchanged(package, before)

    def test_structured_output_requires_object_and_unambiguous_positive_state(self):
        package, result, probe, command, before = self.optional_result("optional-structured-types")
        rejected = {
            "explicit-unavailable": {"state": "unavailable", "reason": "synthetic failed function after available probe"},
            "explicit-fail": {"state": "fail"},
            "missing-state": {"artifacts": ["present-but-not-proven"]},
            "untyped-state": {"state": None},
            "numeric-state": {"state": 0},
            "scalar": "42",
            "boolean": "true",
            "wrapper-not-pass": {"state": "pass_with_unavailable_optional_checks"},
            "contradictory-state-status": {"state": "pass", "status": "fail"},
            "unknown-state": {"state": "maybe"},
        }
        for name, payload in rejected.items():
            with self.subTest(name=name):
                self.assertIsNotNone(validator._optional_output_failure(json.dumps(payload)))
        for name, text in {
            "malformed": '{"state":pass}',
            "trailing-text": '{"state":"pass"}\nnot-json',
            "null": "null",
            "list": '[{"state":"pass"}]',
            "string": '"pass"',
            "duplicate-state": '{"state":"unavailable","state":"pass"}',
            "mixed-json-sequence": '{"state":"pass"}\n{"state":"unavailable"}',
        }.items():
            with self.subTest(name=name):
                self.assertIsNotNone(validator._optional_output_failure(text))
        accepted = [
            {"state": "pass", "nested": {"status": "captured"}},
            {"state": "pass", "status": "pass"},
            {"status": "pass"},
        ]
        for payload in accepted:
            self.assertIsNone(validator._optional_output_failure(json.dumps(payload)))
        self.assertIsNone(validator._optional_output_failure("\n".join(json.dumps(payload) for payload in accepted)))
        for text in ("", "Chromium 159.0.8154.112", "SVG rendering completed"):
            self.assertIsNone(validator._optional_output_failure(text), text)
        self.assert_source_unchanged(package, before)

    def test_structured_positive_with_declared_artifacts_and_probe_stays_pass(self):
        package, result, probe, command, before = self.optional_result("optional-structured-positive")
        data = result["data"]
        optional = data["optional_checks"][0]
        expected_id = "expected-time-led-state"
        optional["expected_artifact_ids"] = [expected_id]
        optional["probe_argv"] = [sys.executable, "-B", "-c", "print('runtime-present-not-a-ui-pass')"]
        source = package / "expected/primary.json"
        code = (
            "import json,pathlib,shutil,sys;"
            "shutil.copyfile(sys.argv[1],sys.argv[2]);"
            "print(json.dumps({'state':'pass','captures':[{'status':'captured'}]}))"
        )
        optional["command_argv"] = [sys.executable, "-B", "-c", code, str(source), "{scratch}/primary.json"]
        validator.probe_optional_checks(result, package)
        self.assertEqual("pass", result["state"], result)
        self.assertEqual([], result["errors"])
        check = result["optional_checks"][0]
        self.assertEqual("pass", check["state"])
        self.assertIn("runtime-present-not-a-ui-pass", check["probe_output"])
        self.assertEqual({"primary.json": validator.sha256_file(source)}, check["output_hashes"])
        self.assert_source_unchanged(package, before)


class StructuredStreamTests(unittest.TestCase):
    def setUp(self):
        self.optional_fixture = OptionalRuntimeTests("test_successful_probe_and_command_pass")
        self.optional_fixture.setUp()

    def tearDown(self):
        self.optional_fixture.tearDown()
    def run_protocol_child(self, check_id, code):
        package, result, probe, command, before = OptionalRuntimeTests.optional_result(self.optional_fixture, check_id)
        option = result["data"]["optional_checks"][0]
        option["probe_argv"] = [sys.executable, "-B", "-c", "print('runtime-present-not-a-ui-pass')"]
        option["command_argv"] = [sys.executable, "-B", "-c", code]
        validator.probe_optional_checks(result, package)
        OptionalRuntimeTests.assert_source_unchanged(self.optional_fixture, package, before)
        return result

    def test_prefixed_unavailable_exit_zero_and_large_prefix_fail(self):
        result = self.run_protocol_child(
            "optional-mixed-prefix",
            "import json; print('warning line'); print(json.dumps({'state':'unavailable','reason':'synthetic failed function after available probe'}))",
        )
        self.assertEqual("fail", result["state"])
        check = result["optional_checks"][0]
        self.assertEqual("fail", check["state"])
        self.assertEqual(0, check["exit_code"])
        self.assertIn("structured state", check["output"])
        self.assertIn("unavailable", check["output"])
        self.optional_fixture.assertCode(result, "optional_check_failed")
        huge_prefix = "ordinary log line\n" * 30000 + json.dumps({"state": "pass"})
        self.assertIn("text before structured JSON", validator._optional_output_failure(huge_prefix))
        self.assertIn("trailing text", validator._optional_output_failure(json.dumps({"state": "pass"}) + " trailing text"))
        malformed_fence = "```json\n" + json.dumps({"state": "pass"})
        self.assertIn("unterminated", validator._optional_output_failure(malformed_fence))

    def test_explicit_fenced_json_and_bom_policies(self):
        positive_fence = "```json\n" + json.dumps({"state": "pass"}) + "\n```\n"
        self.assertIsNone(validator._optional_output_failure(positive_fence))
        self.assertIsNone(validator._optional_output_failure("```json\n" + json.dumps({"state": "pass"}) + "\n" + json.dumps({"status": "pass"}) + "\n```\n"))
        self.assertIsNone(validator._optional_output_failure("\ufeff" + json.dumps({"state": "pass"})))
        self.assertIsNotNone(validator._optional_output_failure("\ufeff" + json.dumps({"state": "unavailable"})))
        self.assertIn("BOM", validator._optional_output_failure("\ufeff\ufeff" + json.dumps({"state": "pass"})))
        self.assertIn("BOM", validator._optional_output_failure("\ufeffSVG rendering completed"))
        self.assertIn("text before structured JSON", validator._optional_output_failure("# Comment\n" + positive_fence))
        self.assertIn("unterminated", validator._optional_output_failure("```json\n" + json.dumps({"state": "pass"})))
        self.assertIn("outside", validator._optional_output_failure(positive_fence + "# trailing"))
        self.assertIn("trailing", validator._optional_output_failure(json.dumps({"state": "pass"}) + "\nnot-json"))
        positive = json.dumps({"state": "pass"})
        self.assertIsNotNone(validator._optional_output_failure(positive[:-1]))
        self.assertIsNone(validator._optional_output_failure('{"state":"pass"}\n{"status":"pass"}'))
        self.assertIsNotNone(validator._optional_output_failure('{"state":"pass"}\n{"state":"unavailable"}'))
        self.assertIsNotNone(validator._optional_output_failure(positive_fence.replace("json", "text")))
        self.assertIsNone(validator._optional_output_failure("Chromium 159.0.8154.112"))
        self.assertIsNone(validator._optional_output_failure("SVG rendering completed"))

    def test_stdout_and_stderr_are_evaluated_separately(self):
        self.assertIsNone(validator._optional_output_failure('{"state":"pass"}', "warning text only"))
        stderr_pass = self.run_protocol_child(
            "optional-stderr-positive",
            "import json,sys; sys.stdout.write('SVG rendering completed\\n'); sys.stderr.write(json.dumps({'state':'pass'}))",
        )
        self.assertEqual("pass", stderr_pass["state"], stderr_pass)
        stderr_failure = self.run_protocol_child(
            "optional-stderr-failure",
            "import json,sys; sys.stdout.write('SVG rendering completed\\n'); sys.stderr.write(json.dumps({'state':'unavailable'}))",
        )
        self.assertEqual("fail", stderr_failure["state"])
        self.assertEqual(0, stderr_failure["optional_checks"][0]["exit_code"])
        self.assertIn("stderr", stderr_failure["optional_checks"][0]["output"])
        self.optional_fixture.assertCode(stderr_failure, "optional_check_failed")
        self.assertIn("stderr", validator._optional_output_failure(
            "warning text", "warning line\n" + json.dumps({"state": "unavailable"})))
        self.assertIn("stdout", validator._optional_output_failure('{"state":pass}', json.dumps({"state": "pass"})))
        self.assertIn("stdout", validator._optional_output_failure(
            json.dumps({"state": "unavailable"}), json.dumps({"state": "pass"})))
        self.assertIsNone(validator._optional_output_failure("Chromium 159.0.8154.112", "ordinary warning text"))

        dbus_log = (
            "[1484602:1484602:0101/063140.793019:ERROR:dbus/object_proxy.cc:572] "
            "Failed to call method: org.freedesktop.DBus.NameHasOwner\n"
            "92811 bytes written to file /tmp/example.png\n"
        )
        # Human SDK logs, even with bracket prefixes, are not JSON reports.
        self.assertIsNone(validator._optional_output_failure("", dbus_log))
        self.assertIsNone(validator._optional_output_failure('{"state":"pass"}', dbus_log))
        self.assertIsNotNone(validator._optional_output_failure("", '[{"state":"pass"}]'))
        self.assertIsNotNone(validator._optional_output_failure("", '[[{"state":"pass"}]'))
        self.assertIn("stderr", validator._optional_output_failure(
            "SVG render completed", dbus_log + json.dumps({"state": "unavailable"})))

    def test_arrays_scalars_and_prefixed_values_cannot_become_legacy(self):
        cases = {
            "prefix_array_unavailable": "warning line\n" + json.dumps(["unavailable"]),
            "prefix_quoted_unavailable": "warning line\n" + json.dumps("unavailable"),
            "prefix_null": "warning line\nnull",
            "prefix_scalar_pass": "warning line\n" + json.dumps("pass"),
            "prefix_scalar_42": "warning line\n42",
            "prefix_json_unavailable": "warning line\n" + json.dumps({"state": "unavailable"}),
        }
        for name, text in cases.items():
            with self.subTest(name=name):
                self.assertIsNotNone(validator._optional_output_failure(text), name)
        result = self.run_protocol_child(
            "optional-prefix-array",
            "import json,sys; print('warning line'); sys.stdout.write(json.dumps(['unavailable']))",
        )
        self.assertEqual("fail", result["state"])
        self.assertEqual(0, result["optional_checks"][0]["exit_code"])
        self.assertIn("optional_check_failed", [error["code"] for error in result["errors"]])
        self.assertIsNone(validator._optional_output_failure(
            json.dumps({"state": "pass"}) + "\n" + json.dumps({"status": "pass"})))

    def test_fenced_result_always_requires_positive_json_objects(self):
        plain_bodies = ["unavailable", "pass", "JSON pass", "JSONpass", "null", "true", "42"]
        for body in plain_bodies:
            with self.subTest(body=body):
                error = validator._optional_output_failure("```json\n" + body + "\n```\n")
                self.assertIsInstance(error, str)
                if body in ("null", "true", "42"):
                    self.assertIn("structured result must be a JSON object", error)
                else:
                    self.assertIn("fenced result must be complete positive JSON object", error)
        for body in ["[\"unavailable\"]", '"unavailable"', '{"state":pass}']:
            with self.subTest(wrong_object=body):
                self.assertIsNotNone(validator._optional_output_failure("```json\n" + body + "\n```\n"))
        successful = "```json\n" + json.dumps({"state": "pass"}) + "\n" + json.dumps({"status": "pass"}) + "\n```\n"
        self.assertIsNone(validator._optional_output_failure(successful))

    def test_bracket_and_curly_dbus_logs_stay_human_readable(self):
        log = (
            "[1484602:1:0101/063140.793019:ERROR:dbus/object_proxy.cc:572] "
            "Failed to call method: org.freedesktop.DBus.NameHasOwner {name=org.x}\n"
            "92811 bytes written to file /tmp/example.png\n"
        )
        self.assertIsNone(validator._optional_output_failure("SVG rendering completed\n", log))
        self.assertIsNone(validator._optional_output_failure(
            json.dumps({"state": "pass"}), log))
        result = self.run_protocol_child(
            "optional-dbus-with-brace",
            "import sys; sys.stdout.write('SVG rendering completed\\n'); "
            "sys.stderr.write(" + repr(log) + ")",
        )
        self.assertEqual("pass", result["state"], result)
        self.assertEqual([], result["errors"])
        self.assertEqual(0, result["optional_checks"][0]["exit_code"])
        self.assertIn("text before structured JSON", validator._optional_output_failure(
            "warning\n" + json.dumps({"state": "pass"})))

    def test_inline_json_array_is_not_a_bracketed_human_log(self):
        self.assertIsNotNone(validator._optional_output_failure('warning ["unavailable"]'))
        self.assertIsNotNone(validator._optional_output_failure('warning ["pass"]'))
        self.assertIsNotNone(validator._optional_output_failure('warning []'))
        self.assertIsNotNone(validator._optional_output_failure("warning [123] text"))
        for legitimate in ("warning [0x123] text", "[120:dbus] WARNING bus disconnected at [0x123]"):
            with self.subTest(legitimate=legitimate):
                self.assertIsNone(validator._optional_output_failure(legitimate))
        self.assertIsNone(validator._optional_output_failure(
            json.dumps({"state": "pass"}) + "\n" + json.dumps({"status": "pass"})))
        result = self.run_protocol_child(
            "optional-inline-array",
            "import json; print('warning '+json.dumps(['unavailable']))",
        )
        self.assertEqual("fail", result["state"])
        self.assertEqual(0, result["optional_checks"][0]["exit_code"])
        self.assertEqual(["optional_check_failed"], [error["code"] for error in result["errors"]])


class NativeShellTests(ReferenceFixture):

    def test_structurally_valid_synthetic_native_shell(self):
        package, data = self.copy_package("synthetic-native", native=True)
        result = self.validate(package, run_checks=True)
        self.assertEqual([], result["errors"], result["errors"])
        self.assertEqual("native-gui", result["medium"])

    def test_native_shell_missing_for_all_four_required_ids(self):
        mapping = {
            "brutalist-diagnostic": "brutalist",
            "product-geometry-instrument": "product-geometry",
            "immersive-controller": "immersive-webgl",
            "craft-annotation": "craft-restraint",
        }
        for reference_id, base in mapping.items():
            with self.subTest(reference_id=reference_id):
                package, data = self.copy_package(reference_id, native=True)
                data["atlas_base"] = base
                del data["native_shell"]
                self.save(package, data)
                result = self.validate(package, run_checks=True)
                self.assertCode(result, "native_shell_missing")
                self.assertEqual([], result["checks"], "valid JSON headless evidence must not execute as native coverage")

    def test_native_json_entrypoint_cannot_replace_shell(self):
        package, data = self.copy_package("synthetic-native", native=True)
        data["native_shell"]["entrypoint"] = "expected/primary.json"
        data["demo"]["entrypoint"] = "expected/primary.json"
        self.save(package, data)
        self.assertCode(self.validate(package), "native_shell_missing")

    def test_missing_native_lock_and_lock_mismatch(self):
        package, data = self.copy_package("synthetic-native", native=True)
        (package / "demo/dependencies.lock.json").unlink()
        self.save(package, data)
        self.assertCode(self.validate(package), "path_missing")
        package, data = self.copy_package("synthetic-native", native=True)
        (package / "demo/dependencies.lock.json").write_text('{"dependencies": [{"name": "unexpected"}]}', encoding="utf-8")
        self.save(package, data)
        self.assertCode(self.validate(package), "dependency_lock_mismatch")

    def test_missing_native_to_core_linkage_and_adapter(self):
        package, data = self.copy_package("synthetic-native", native=True)
        source = (package / "demo/native.py").read_text(encoding="utf-8")
        source = source.replace("import core", "# no shared model").replace("core.build_result", "None")
        (package / "demo/native.py").write_text(source, encoding="utf-8")
        self.save(package, data)
        self.assertCode(self.validate(package), "native_core_linkage_missing")
        package, data = self.copy_package("synthetic-native", native=True)
        source = (package / "demo/native.py").read_text(encoding="utf-8").replace("tkinter", "json")
        (package / "demo/native.py").write_text(source, encoding="utf-8")
        self.save(package, data)
        self.assertCode(self.validate(package), "native_adapter_missing")

    def test_native_main_flow_and_headless_link_must_resolve(self):
        package, data = self.copy_package("synthetic-native", native=True)
        data["native_shell"]["main_flow"] = ["missing-widget"]
        data["headless_core"]["verification_check_id"] = "optional-only"
        self.save(package, data)
        result = self.validate(package)
        self.assertCode(result, "native_main_flow_missing")
        self.assertCode(result, "headless_check_link_missing")

    def test_native_dependency_range_is_rejected(self):
        package, data = self.copy_package("synthetic-native", native=True)
        dependency = {"name": "example", "version": ">=1.0", "source": "local fixture", "integrity_or_local_evidence": "demo/dependencies.lock.json"}
        data["native_shell"]["dependencies"] = [dependency]
        (package / "demo/dependencies.lock.json").write_text(json.dumps({"schema_version": 1, "dependencies": [dependency]}) + "\n", encoding="utf-8")
        self.save(package, data)
        self.assertCode(self.validate(package), "dependency_not_exact")


class TraceTests(ReferenceFixture):
    def setUp(self):
        super().setUp()
        self.data = json.loads((PACKAGE / "reference.json").read_text(encoding="utf-8"))
        self.trace = json.loads((PACKAGE / "reference-transfer.trace.json").read_text(encoding="utf-8"))

    def assertTraceCode(self, trace, code):
        errors = validator.validate_trace(trace, self.data, PACKAGE, SCHEMA)
        self.assertIn(code, {error["code"] for error in errors}, errors)

    def test_real_trace_has_resolvable_causal_chain(self):
        self.assertEqual([], validator.validate_trace(self.trace, self.data, PACKAGE, SCHEMA))

    def test_trace_missing_link_and_package_hash(self):
        trace = copy.deepcopy(self.trace)
        trace["decisions"][0]["observation_ids"] = ["not-observed"]
        self.assertTraceCode(trace, "id_reference_missing")
        trace = copy.deepcopy(self.trace)
        trace["reference_package_sha256"] = "0" * 64
        self.assertTraceCode(trace, "trace_package_hash_mismatch")

    def test_trace_same_content_and_hypothesis_are_mandatory(self):
        trace = copy.deepcopy(self.trace)
        trace["same_content_alternatives"][0]["content_fixture_sha256"] = "0" * 64
        self.assertTraceCode(trace, "trace_same_content_mismatch")
        trace = copy.deepcopy(self.trace)
        trace["decisions"][0]["hypothesis_label"] = "observed"
        self.assertTraceCode(trace, "schema_const")

    def test_render_cannot_pass_without_capture(self):
        trace = copy.deepcopy(self.trace)
        trace["render_critiques"][0]["status"] = "inspected"
        trace["verification"]["render_status"] = "inspected"
        self.assertTraceCode(trace, "render_false_pass")

    def test_unresolved_evidence_and_retrospective_chain_fail(self):
        trace = copy.deepcopy(self.trace)
        trace["evidence"][0]["label"] = "unresolved"
        self.assertTraceCode(trace, "trace_evidence_mismatch")
        trace["evidence"][0]["label"] = "published"
        trace["created_at"] = "2020-01-01T00:00:00Z"
        errors = validator.validate_trace(trace, self.data, PACKAGE, SCHEMA)
        self.assertIn("retrospective_evidence", {error["code"] for error in errors})
        trace = copy.deepcopy(self.trace)
        trace["evidence"][0] = dict(trace["evidence"][0], evidence_id="ev-render-unresolved", label="unresolved", source_id="original-repair-availability")
        self.assertTraceCode(trace, "trace_unresolved_transfer")


class CoverageTests(ReferenceFixture):
    def summary(self, reference_id, base, medium, errors=None, native=True):
        return {
            "reference_id": reference_id, "atlas_base": base, "medium": medium,
            "status": "ready", "errors": errors or [], "checks": [{"state": "pass"}],
            "data": {"native_shell": {"entrypoint": "demo/native.py"} if native and medium == "native-gui" else None,
                     "headless_core": {"entrypoint": "demo/core.py"} if native and medium == "native-gui" else None},
        }

    def balanced(self):
        layout = {
            "swiss-availability": ("swiss", "web"), "swiss-measure": ("swiss", "static"),
            "editorial-reading": ("editorial", "web"), "editorial-sequence": ("editorial", "static"),
            "brutalist-diagnostic": ("brutalist", "native-gui"), "brutalist-notice": ("brutalist", "static"),
            "product-geometry-spec": ("product-geometry", "web"), "product-geometry-instrument": ("product-geometry", "native-gui"),
            "immersive-progressive": ("immersive-webgl", "web"), "immersive-controller": ("immersive-webgl", "native-gui"),
            "craft-annotation": ("craft-restraint", "native-gui"), "craft-restraint-proof": ("craft-restraint", "static"),
        }
        return [self.summary(key, *value) for key, value in layout.items()]

    def test_exact_twelve_and_forward_compatible_minimum(self):
        balanced = self.balanced()
        self.assertEqual("pass", validator.validate_coverage(balanced)["state"])
        self.assertEqual("pass", validator.validate_coverage(balanced, exact_initial=True)["state"])
        expanded = balanced + [self.summary("extra-reference", "swiss", "web")]
        architecture = validator.validate_coverage(expanded)
        self.assertEqual("pass", architecture["state"], architecture["errors"])
        self.assertEqual(13, architecture["ready"])
        self.assertEqual("fail", validator.validate_coverage(expanded, exact_initial=True)["state"])

    def test_invalid_totals_base_medium_duplicates_and_native_pairs(self):
        missing = self.balanced()[:-1]
        coverage = validator.validate_coverage(missing)
        self.assertIn("invalid_ready_total", {error["code"] for error in coverage["errors"]})
        self.assertIn("incomplete_base_coverage", {error["code"] for error in coverage["errors"]})
        self.assertIn("incomplete_medium_coverage", {error["code"] for error in coverage["errors"]})
        duplicate = self.balanced()
        duplicate[-1]["reference_id"] = duplicate[0]["reference_id"]
        self.assertIn("duplicate_id", {error["code"] for error in validator.validate_coverage(duplicate)["errors"]})
        headless_only = self.balanced()
        for item in headless_only:
            if item["medium"] == "native-gui":
                item["data"]["native_shell"] = None
        coverage = validator.validate_coverage(headless_only)
        self.assertIn("native_shell_missing", {error["code"] for error in coverage["errors"]})

    def test_candidate_and_failed_required_checks_do_not_count(self):
        references = self.balanced()
        references[0]["status"] = "candidate"
        references[1]["checks"] = [{"state": "fail"}]
        coverage = validator.validate_coverage(references)
        self.assertEqual(10, coverage["ready"])
        self.assertEqual("fail", coverage["state"])

    def test_complete_synthetic_corpus_executes_all_twelve_including_four_native_structures(self):
        root = self.temp / "complete-executable"
        root.mkdir()
        shutil.copy2(EXECUTABLE / "schema.json", root / "schema.json")
        for summary in self.balanced():
            reference_id = summary["reference_id"]
            package, data = self.copy_package(reference_id, native=summary["medium"] == "native-gui")
            data["atlas_base"] = summary["atlas_base"]
            data["medium"] = summary["medium"]
            self.save(package, data)
            shutil.move(str(package), root / reference_id)
        report = validator.validate_root(root, complete=True, exact_initial=True, run_checks=True)
        self.assertEqual([], report["errors"])
        self.assertEqual("pass", report["coverage"]["state"], report["coverage"]["errors"])
        self.assertEqual("pass", report["initial_corpus"]["state"], report["initial_corpus"]["errors"])
        self.assertTrue(all(item["state"] != "fail" for item in report["references"]))
        self.assertEqual(12, report["coverage"]["ready"])
        self.assertEqual(set(validator.NATIVE_IDS), set(report["coverage"]["native_shell_headless_pairs"]))
        self.assertFalse((root / "INDEX.md").exists())


@unittest.skipUnless(
    shutil.which("chromedriver") and shutil.which("chromium"),
    "REAL BROWSER SKIP: chromedriver and chromium are both required",
)
class RealChromiumNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="swiss-chromedriver-")
        cls.chromium = shutil.which("chromium")
        cls.driver_log = (Path(cls.temp.name) / "chromedriver.log").open("wb")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        cls.process = subprocess.Popen(
            [shutil.which("chromedriver"), f"--port={cls.port}", "--allowed-ips=127.0.0.1", "--log-level=WARNING"],
            stdout=cls.driver_log, stderr=subprocess.STDOUT,
        )
        for _ in range(60):
            if cls.process.poll() is not None:
                raise RuntimeError("ChromeDriver exited before accepting sessions")
            try:
                cls.raw("GET", "/status")
                break
            except OSError:
                import time
                time.sleep(0.1)
        else:
            raise RuntimeError("ChromeDriver did not become ready")

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        try:
            cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)
        cls.driver_log.close()
        cls.temp.cleanup()

    @classmethod
    def raw(cls, method, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        connection = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=35)
        connection.request(method, path, body=body, headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        raw = response.read()
        connection.close()
        decoded = json.loads(raw.decode("utf-8")) if raw else {}
        if response.status >= 400:
            raise AssertionError(f"WebDriver {method} {path}: {response.status}: {decoded}")
        return decoded.get("value")

    def setUp(self):
        value = self.raw("POST", "/session", {"capabilities": {"alwaysMatch": {
            "browserName": "chrome",
            "goog:chromeOptions": {"binary": self.chromium, "args": [
                "--headless=new", "--no-sandbox", "--disable-gpu",
                "--disable-background-networking", "--no-proxy-server", "--window-size=1440,900",
            ]},
        }}})
        self.session = value["sessionId"]

    def tearDown(self):
        if hasattr(self, "session"):
            self.raw("DELETE", f"/session/{self.session}")

    def request(self, method, suffix, payload=None):
        return self.raw(method, f"/session/{self.session}{suffix}", payload)

    def open_demo(self, name="index.html"):
        self.request("POST", "/url", {"url": (PACKAGE / "demo" / name).as_uri()})
        self.assertEqual("mon-0900-brake", self.execute("return document.activeElement.dataset.slotId || 'mon-0900-brake'"))

    def execute(self, script):
        return self.request("POST", "/execute/sync", {"script": script, "args": []})

    def key(self, key):
        active = self.request("GET", "/element/active")
        element_id = active["element-6066-11e4-a52e-4f735466cecf"]
        self.request("POST", f"/element/{element_id}/value", {"text": key})
        return self.execute("return document.activeElement.dataset.slotId")

    def focus(self, slot_id):
        self.execute(f"document.querySelector('[data-slot-id=\"{slot_id}\"]').focus(); return true;")

    def test_real_four_direction_grid_navigation_and_collision(self):
        self.open_demo()
        self.focus("mon-0900-brake")
        self.assertEqual("tue-0900-gear", self.key("\ue014"), "ArrowRight")
        self.assertEqual("tue-1000-brake", self.key("\ue015"), "ArrowDown")
        self.assertEqual("mon-1000-gear", self.key("\ue012"), "ArrowLeft")
        self.assertEqual("mon-0900-brake", self.key("\ue013"), "ArrowUp")
        self.assertEqual("mon-1000-gear", self.key("\ue015"), "ArrowDown into occupied slot")
        self.key("\ue007")
        self.assertEqual("mon-1000-gear", self.execute("return document.activeElement.dataset.slotId"))
        self.assertEqual("true", self.execute("return document.querySelector('[data-slot-id=\"mon-1000-gear\"]').getAttribute('aria-disabled')"))
        self.assertEqual("true", self.execute("return document.querySelector('[data-slot-id=\"mon-0900-brake\"]').getAttribute('aria-pressed')"))
        self.assertIn("remains selected", self.execute("return document.getElementById('status').textContent"))

    def test_real_enter_selects_available_and_day_collision_keeps_current_focus(self):
        self.open_demo()
        self.focus("mon-0900-brake")
        self.key("\ue014")
        self.key("\ue007")
        self.assertEqual("true", self.execute("return document.querySelector('[data-slot-id=\"tue-0900-gear\"]').getAttribute('aria-pressed')"))
        self.open_demo("day-grouped.html")
        self.focus("mon-1000-gear")
        self.key("\ue007")
        self.assertEqual("mon-1000-gear", self.execute("return document.activeElement.dataset.slotId"))
        self.assertEqual("true", self.execute("return document.querySelector('[data-slot-id=\"mon-0900-brake\"]').getAttribute('aria-pressed')"))
        self.assertIn("remains selected", self.execute("return document.getElementById('status').textContent"))

    def test_real_390px_scroll_affordance_and_second_day_access(self):
        self.open_demo()
        self.request("POST", "/window/rect", {"width": 390, "height": 844, "x": 0, "y": 0})
        metrics = self.execute("""
          const root = document.getElementById('availability');
          const note = document.getElementById('grid-scroll-note');
          root.scrollLeft = root.scrollWidth;
          const second = document.querySelector('[data-slot-id=\"tue-0900-gear\"]').getBoundingClientRect();
          const bounds = root.getBoundingClientRect();
          return {pageWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth, noteDisplay: getComputedStyle(note).display,
            noteText: note.textContent, describedBy: root.getAttribute('aria-describedby'),
            overflowX: getComputedStyle(root).overflowX, scrollWidth: root.scrollWidth,
            clientWidth: root.clientWidth, tabIndex: root.tabIndex,
            secondVisible: second.left >= bounds.left - 1 && second.right <= bounds.right + 1};
        """)
        self.assertLessEqual(metrics["pageWidth"], metrics["innerWidth"])
        self.assertNotEqual("none", metrics["noteDisplay"])
        self.assertIn("Tue 12 Jan", metrics["noteText"])
        self.assertEqual("grid-scroll-note", metrics["describedBy"])
        self.assertEqual("auto", metrics["overflowX"])
        self.assertGreater(metrics["scrollWidth"], metrics["clientWidth"])
        self.assertEqual(0, metrics["tabIndex"])
        self.assertTrue(metrics["secondVisible"], metrics)


def _sentinel_payload(target, outcome):
    return {"protocol": "helix-network-sentinel/v1", "network": {
        "kind": "ipv4", "transport": "http-over-tcp", "host": "192.0.2.1",
        "port": 80, "dns_used": False, "url": target,
    }, "outcome": outcome}


def _sentinel_child(target, outcome, exit_status):
    return [sys.executable, "-c", (
        "import json,sys; "
        f"print(json.dumps({_sentinel_payload(target, outcome)!r})); sys.exit({exit_status})"
    )]


class SentinelTests(unittest.TestCase):
    def test_no_namespace_fails_even_if_numeric_probe_reports_denial(self):
        result = validator.run_network_sentinel()
        self.assertEqual("fail", result["result"])
        self.assertFalse(result["isolation_monitor_evidence"]["verified"])
        self.assertIsInstance(result["outcome"], dict)
        self.assertEqual("http://192.0.2.1/", result["target"])

    def test_structured_denial_without_namespace_still_fails(self):
        target = "http://192.0.2.1/"
        result = validator.run_network_sentinel(argv=_sentinel_child(
            target, {"type": "network_denied", "exception_type": "OSError", "errno": 101}, 41,
        ))
        self.assertTrue(result["denial_verified"])
        self.assertEqual("fail", result["result"])

    def test_invalid_dns_target_cannot_be_network_evidence(self):
        result = validator.run_network_sentinel(target="https://example.invalid/")
        self.assertEqual("fail", result["result"])
        self.assertEqual("invalid_target", result["outcome"]["type"])
        self.assertFalse(result["denial_verified"])

    def test_network_sentinel_unexpected_success(self):
        target = "http://192.0.2.1/"
        result = validator.run_network_sentinel(argv=_sentinel_child(
            target, {"type": "http_response", "http_status": 302, "bytes_read": 60}, 0,
        ))
        self.assertEqual("fail", result["result"])
        self.assertEqual("http_response", result["outcome"]["type"])
        self.assertFalse(result["denial_verified"])

    def test_ordinary_nonzero_command_does_not_inherit_sentinel_exception(self):
        result = validator.run_network_sentinel(argv=[sys.executable, "-c", "raise ValueError('not network denial')"])
        self.assertEqual("fail", result["result"])
        self.assertEqual("protocol_error", result["outcome"]["type"])
        self.assertFalse(result["denial_verified"])

    def test_process_declaration_cannot_fake_validate_root_offline_proof(self):
        report = validator.validate_root(
            EXECUTABLE, run_checks=False, network_sentinel=True,
            isolation_mechanism="linux-user-network-namespace",
            isolation_command="unshare -Urn -- deliberately-not-executed",
        )
        self.assertEqual("failed", report["offline_proof"])
        self.assertEqual("fail", report["state"])
        self.assertFalse(report["network_isolation"]["verified"])
        self.assertIn("isolation_annotations_not_evidence", report)

    @unittest.skipUnless(shutil.which("unshare"), "OS ISOLATION SKIP: Linux unshare is unavailable")
    def test_real_unshare_namespace_and_structured_direct_http_denial(self):
        with tempfile.TemporaryDirectory(prefix="real-offline-proof-") as temp:
            report_path = Path(temp) / "offline.json"
            command = (
                "exec 3</proc/self/ns/net; exec unshare -Urn -- "
                f"{sys.executable} -B {VALIDATOR_PATH} --root {EXECUTABLE} "
                f"--network-sentinel --network-reference-fd 3 --report {report_path}"
            )
            completed = validator.GroupExecutor().run([
                "sh", "-c", command,
            ], capture_output=True, text=True, timeout=90, check=False,
                phase="real-unshare-namespace")
            self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual("proven", report["offline_proof"])
            self.assertTrue(report["network_isolation"]["verified"])
            self.assertTrue(report["network_isolation"]["distinct_from_reference"])
            sentinel = report["sentinel_results"][0]
            self.assertEqual("pass", sentinel["result"])
            self.assertTrue(sentinel["denial_verified"])
            self.assertEqual("network_denied", sentinel["outcome"]["type"])
            self.assertEqual("ipv4", sentinel["network"]["kind"])
            self.assertFalse(sentinel["network"]["dns_used"])


def sha(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()
