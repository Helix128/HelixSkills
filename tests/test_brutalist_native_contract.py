import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE = REPO_ROOT / "skills/helix-design/references/executable/brutalist/brutalist-diagnostic"
NATIVE = PACKAGE / "demo/native.py"
VERIFY = PACKAGE / "verify"
XVFB = shutil.which("xvfb-run")
CAPTURE = shutil.which("import")
REAL_UI = bool(XVFB and CAPTURE)
REAL_UI_REASON = "REAL private Tk/X11 skip: xvfb-run and ImageMagick import are required"


def living_group_members(pgid):
    result = subprocess.run(
        ["ps", "-eo", "pid=,stat=,pgid="], capture_output=True, text=True, timeout=15, check=False,
    )
    members = []
    for row in result.stdout.splitlines():
        values = row.split(None, 2)
        if len(values) == 3 and values[2] == str(pgid) and not values[1].startswith("Z"):
            members.append(row.strip())
    return members


def finish_private_process_group(pgid):
    """Close only this test's group; SIGCHLD drives a two-second bounded cleanup."""
    if not living_group_members(pgid):
        return
    deadline = time.monotonic() + 2
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        return
    forced = False
    while True:
        members = living_group_members(pgid)
        if not members:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            if forced:
                raise AssertionError(f"private process-group survivors after bounded cleanup: {members}")
            os.killpg(pgid, signal.SIGKILL)
            forced = True
            continue
        try:
            # This is an event-driven wait bounded by the one remaining budget,
            # not a fixed sleep intended to make an unready runtime look ready.
            signal.sigtimedwait({signal.SIGCHLD}, remaining)
        except TimeoutError:
            continue
        except InterruptedError:
            continue


def private_execute(package, root, entrypoint, arguments, expect_failure=False):
    """Use one private, bounded real-Tk process group and return actual evidence."""
    root = Path(root)
    package = Path(package)
    root.mkdir(parents=True, exist_ok=True)
    home = root / "home"
    home.mkdir(exist_ok=True)
    (root / "evidence").mkdir(exist_ok=True)
    authority = root / "Xauthority.native"
    authority.touch(mode=0o600, exist_ok=True)
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "XAUTHORITY": str(authority),
    }
    command = [
        XVFB, "-d", "-e", str(root / "xvfb.log"),
        "-f", str(authority), "-s", "-screen 0 1920x1200x24 -nolisten tcp",
        sys.executable, "-B", str(package / "demo" / entrypoint),
        *arguments,
    ]
    process = subprocess.Popen(
        command, cwd=root, env=environment, start_new_session=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=45)
    except subprocess.TimeoutExpired as exc:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            stdout, stderr = process.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate(timeout=2)
        (root / "native.log").write_text(stdout + stderr, encoding="utf-8")
        finish_private_process_group(process.pid)
        raise AssertionError("real Tk process exceeded 45s; process group was reaped, not reported available") from exc
    (root / "native.log").write_text(stdout + stderr, encoding="utf-8")
    finish_private_process_group(process.pid)
    if expect_failure:
        if process.returncode == 0:
            raise AssertionError("negative native case unexpectedly passed")
        return {"exit_code": process.returncode, "log": stdout + stderr, "root": root}
    if process.returncode:
        raise AssertionError(f"real native runtime failed with exit {process.returncode}: {stdout + stderr}")
    return json.loads(stdout)


def copied_variant(target, old, new):
    """Copy source for explicit negative runtime behavior; no Tk monkeypatching."""
    package = Path(target) / "brutalist-diagnostic"
    package.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(PACKAGE, package)
    source = package / "demo/native.py"
    content = source.read_text(encoding="utf-8")
    if content.count(old) != 1:
        raise AssertionError(f"negative fixture target is not unique: {old}")
    source.write_text(content.replace(old, new), encoding="utf-8")
    return package


class HeadlessContractTests(unittest.TestCase):
    def test_required_core_preserves_transition_and_focus_negative_paths(self):
        with tempfile.TemporaryDirectory(prefix="t413-headless-") as directory:
            completed = subprocess.run(
                [sys.executable, "-B", str(VERIFY), "--output-root", directory],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertEqual(0, completed.returncode, completed.stderr)
            report = json.loads(completed.stdout)
            self.assertEqual("pass", report["state"])
            self.assertEqual(2, report["runs"])
            self.assertEqual(14, len(report["checks"]))
            names = {
                item["check_id"]
                for run in report["negative_checks"]
                for item in run["checks"]
            }
            self.assertEqual(
                {
                    "missing-selection-preserves-state", "missing-focus-preserves-state",
                    "recheck-transition-guard", "unknown-action-rejected",
                    "no-open-event-preserves-state", "nonstructural-alternative-rejected",
                    "alternative-content-mutation-rejected", "state-proof-mutation-rejected",
                    "focus-proof-mutation-rejected", "duplicate-event-cli-rejection",
                    "unknown-variant-cli-rejection",
                },
                names,
            )

    def test_named_font_and_map_source_contract(self):
        source = NATIVE.read_text(encoding="utf-8")
        self.assertIn('tkfont.nametofont("TkFixedFont")', source)
        self.assertIn("font=self.tree_font.name", source)
        self.assertNotIn('font=("TkFixedFont"', source)
        self.assertIn("master.wait_variable(readiness)", source)
        self.assertIn("prepare_native_window(shell)", source)
        self.assertNotIn(".invoke(", source)
        program = ast.parse(source)
        for comparison in (node for node in ast.walk(program) if isinstance(node, ast.Compare)):
            rendered = ast.unparse(comparison)
            if "state_text_widths[" in rendered and "ACKNOWLEDGED" in rendered and any(operator in rendered for operator in (" == ", " != ", " < ", " > ", " <= ", " >= ")):
                self.assertIn("max(state_text_widths.values()", rendered)


@unittest.skipUnless(REAL_UI, REAL_UI_REASON)
class RealPrivateTkContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="t413-real-private-")
        root = Path(cls.directory.name)
        try:
            cls.raw = private_execute(PACKAGE, root / "raw", "native.py", ["--smoke", "--output-root", str(root / "raw/evidence")])
            cls.grouped = private_execute(PACKAGE, root / "grouped", "grouped.py", ["--smoke", "--output-root", str(root / "grouped/evidence")])
            cls.private_root = root
        except BaseException:
            cls.directory.cleanup()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def reports(self):
        return (self.raw, self.grouped)

    def test_real_map_and_return_transition_before_any_later_key(self):
        for report in self.reports():
            ready = report["readiness"]
            self.assertTrue(ready["root_mapped"])
            self.assertTrue(ready["event_tree_mapped"])
            self.assertTrue(ready["acknowledge_button_mapped"])
            self.assertEqual("event-tree", ready["focus_before_first_generated_key"])
            self.assertEqual("event-tree", ready["model_focus_before_first_generated_key"])
            first = report["key_events"][0]
            self.assertEqual("Return", first["keysym"])
            self.assertEqual("acknowledge", first["before_actual_focus"])
            self.assertEqual("acknowledge", first["before_model_focus"])
            self.assertIsNotNone(first["before_widget"])
            self.assertEqual("open", first["before_event_state"])
            self.assertEqual("acknowledged", first["after_event_state"])
            self.assertEqual("recheck", first["after_actual_focus"])
            self.assertEqual("recheck", first["after_model_focus"])
            self.assertTrue(first["actual_event_generate"])
            self.assertFalse(first["invoke_fallback_used"])

    def test_all_nineteen_real_routes_and_expected_state_collisions(self):
        expected_keys = [
            "Return", "Alt-a", "Alt-r", "Alt-n", "Alt-a", "Alt-r", "Alt-a",
            "F6", "Alt-g", "F6", "F6", "Home", "End", "Home", "Tab", "F6",
            "F6", "Tab", "F6",
        ]
        directions = {"raw-flow": "grouped-disclosure", "grouped-disclosure": "raw-flow"}
        for report in self.reports():
            self.assertEqual("pass", report["state"])
            self.assertEqual(19, len(report["steps"]))
            self.assertEqual(19, len(report["key_events"]))
            self.assertEqual(expected_keys, [event["keysym"] for event in report["key_events"]])
            self.assertEqual(directions[report["initial_variant"]], report["final_variant"])
            for event in report["key_events"]:
                self.assertIsNotNone(event["before_actual_focus"], event)
                self.assertEqual(event["target"], event["before_actual_focus"], event)
                self.assertEqual(event["target"], event["before_model_focus"], event)
            collisions = [step["last_collision"] for step in report["steps"] if step["last_collision"]]
            self.assertEqual(["already-acknowledged", "invalid-transition"], collisions)
            boundaries = [event for event in report["key_events"] if event["keysym"] in {"Home", "End"}]
            self.assertEqual(["air-feed", "self-test", "air-feed"], [event["after_selected_event_id"] for event in boundaries])
            for step in report["steps"]:
                self.assertEqual(step["actual_focus"], step["model_focus"], step)

    def test_tree_and_detail_share_the_observed_named_font_not_a_literal_alias_family(self):
        for report in self.reports():
            font = report["layout_observation"]["font"]
            self.assertEqual("TkFixedFont", font["logical_named_font"])
            self.assertEqual("TkFixedFont", font["style_declaration"])
            self.assertNotEqual("TkFixedFont", font["actual_family"])
            self.assertNotEqual("Noto Sans", font["actual_family"])
            self.assertTrue(font["actual_family"].endswith("Mono"), font)
            for key in ("family", "size", "weight", "slant"):
                self.assertEqual(font["source_actual"][key], font["resolved_actual"][key], (key, font))
            self.assertTrue(font["source_is_tk_named_resource"])
            self.assertFalse(font["preferences_overwritten"])

    def test_dynamic_content_and_margin_guarantees_depend_on_measured_font_not_148_100_or_96(self):
        for report in self.reports():
            layout = report["layout_observation"]
            self.assertEqual({"OPEN", "ACKNOWLEDGED", "RESOLVED"}, set(layout["actual_states"]))
            widths = layout["state_text_widths_px"]
            self.assertEqual(widths["ACKNOWLEDGED"], max(widths.values()))
            self.assertEqual("ACKNOWLEDGED", layout["maximum_state_text"])
            self.assertEqual("TkFixedFont", layout["font"]["logical_named_font"])
            for column in ("#0", "state", "reading", "expected"):
                guard = layout["tree_columns"][column]
                self.assertLessEqual(
                    guard["widest_source_px"] + guard["padding_guard_px"], guard["column_px"], guard,
                )
                self.assertEqual(
                    guard["widest_source_px"] + guard["padding_guard_px"], guard["required_with_margin_px"], guard,
                )
            self.assertTrue(layout["selected_detail_source_fully_visible"])
            self.assertIn("no universal state-width constant", layout["margin_basis"])

    def test_actual_own_window_capture_and_hash_exist_without_claiming_universal_font_metrics(self):
        for name, report in (("raw", self.raw), ("grouped", self.grouped)):
            capture = report["capture"]
            self.assertEqual("captured", capture["status"])
            self.assertEqual([1560, 940], capture["pixel_size"])
            path = self.private_root / name / "evidence/native-smoke.png"
            raw = path.read_bytes()
            self.assertEqual(bytes([137, 80, 78, 71, 13, 10, 26, 10]), raw[:8])
            self.assertEqual(capture["pixel_size"], list(struct.unpack(">II", raw[16:24])))
            self.assertEqual(capture["sha256"], hashlib.sha256(raw).hexdigest())

    def test_deliberate_real_clipping_still_fails_after_all_transitions(self):
        with tempfile.TemporaryDirectory(prefix="t413-clipping-") as target:
            package = copied_variant(
                target,
                "width=max(170, state_min), minwidth=state_min",
                "width=1, minwidth=1",
            )
            failure = private_execute(
                package, target, "native.py", ["--smoke", "--output-root", str(Path(target) / "clipped")],
                expect_failure=True,
            )
            self.assertEqual(1, failure["exit_code"])
            self.assertIn("native state cells cannot contain source text after transitions", failure["log"])
            self.assertIn("padding", failure["log"])
            self.assertIn("allotted 1", failure["log"])
            self.assertIn("font=", failure["log"])
            self.assertFalse((Path(target) / "clipped/native-smoke.png").exists())

    def test_real_map_deadline_fails_without_generated_keys_and_reaps_runtime(self):
        with tempfile.TemporaryDirectory(prefix="t413-map-deadline-") as target:
            package = copied_variant(
                target,
                "readiness = prepare_native_window(shell)",
                "root.withdraw()\n    readiness = prepare_native_window(shell)",
            )
            failure = private_execute(
                package, target, "native.py", ["--smoke", "--output-root", str(Path(target) / "never-mapped")],
                expect_failure=True,
            )
            self.assertEqual(1, failure["exit_code"])
            self.assertIn("native map readiness deadline", failure["log"])
            self.assertNotIn("state\": \"pass", failure["log"])
            self.assertFalse((Path(target) / "never-mapped/native-smoke.json").exists())
            self.assertFalse((Path(target) / "never-mapped/native-smoke.png").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
