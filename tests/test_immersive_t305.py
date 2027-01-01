"""Real T305 regression tests for pending views, renderer failure and Tk text entry."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXECUTABLE = ROOT / "skills/helix-design/references/executable/immersive-webgl"
BROWSER_CHECK = EXECUTABLE / "immersive-progressive/demo/browser_check.py"
NATIVE_CHECK = EXECUTABLE / "immersive-controller/demo/native_check.py"


def execute_report(command, output, timeout=240, environment=None):
    completed = subprocess.run(command, cwd=output, capture_output=True, text=True, timeout=timeout, check=False, env=environment)
    if completed.returncode:
        raise AssertionError(f"real directed check failed ({completed.returncode}):\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}")
    return completed


@unittest.skipUnless(shutil.which("chromium") and shutil.which("chromedriver"), "REAL WEBGL REGRESSION SKIP: matching local Chromium/ChromeDriver and real WebGL2 are required")
class BrowserRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="t305-browser-regression-")
        cls.output = Path(cls.temp.name)
        cls.completed = execute_report([
            sys.executable, "-B", str(BROWSER_CHECK), "--regressions-only", "--output-root", str(cls.output)
        ], cls.output)
        cls.report = json.loads((cls.output / "regression.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_same_tick_and_rapid_view_quality_have_current_geometry(self):
        same = self.report["same_tick"]
        for field, expected in (("view", "flow"), ("quality", "detail"), ("revision", 2)):
            self.assertEqual(expected, same["settled"]["state"][field])
            self.assertEqual(expected, same["settled"]["last_frame"][field])
        self.assertEqual((0.0 + 4, 0.0 + 14, 1.1), tuple(same["settled"]["state"]["camera"][key] for key in ("yaw", "pitch", "zoom")))
        self.assertEqual(same["settled"]["state"]["camera"], same["settled"]["last_frame"]["camera"])
        self.assertEqual(1, same["during"]["state"]["revision"])
        self.assertEqual("overview", same["during"]["state"]["view"])
        self.assertEqual("detail", same["during"]["state"]["quality"])
        self.assertEqual(1512, same["settled"]["last_frame"]["primitive_vertices"])
        rapid = self.report["rapid_repeats"]
        self.assertEqual([False, False, True], [item["committed"] for item in rapid["transitions"]])
        self.assertEqual(3, rapid["report"]["state"]["revision"])
        pointer = self.report["pointer_selection"]
        self.assertEqual(["flow"], pointer["pressed"])
        self.assertEqual(["flow"], pointer["poster"])
        self.assertEqual(4, pointer["report"]["state"]["revision"])
        after = self.report["quality_before_after_settle"]["after"]
        self.assertEqual(("overview", "balanced", 7), (after["state"]["view"], after["state"]["quality"], after["state"]["revision"]))

    def test_shader_failure_is_controlled_and_recovers_on_fresh_canvas(self):
        recovery = self.report["renderer_denied_then_recovered"]
        denied = recovery["denied"]
        self.assertIsNone(denied["report"]["backend"])
        self.assertIsNone(denied["report"]["last_frame"])
        self.assertTrue(denied["canvasHidden"])
        self.assertEqual("unavailable", denied["rendererState"])
        self.assertEqual(1, denied["visiblePosters"])
        self.assertEqual(3, denied["articles"])
        self.assertEqual("webgl_initialization_failed", denied["report"]["errors"][0]["kind"])
        self.assertEqual([], denied["page_errors"])
        recovered = recovery["recovered"]
        self.assertEqual("canvas2d", recovered["report"]["backend"]["kind"])
        self.assertTrue(recovered["report"]["backend"]["context_valid"])
        self.assertTrue(recovered["contextFamilyReset"])
        self.assertEqual("overview", recovered["report"]["last_frame"]["view"])
        self.assertEqual("balanced", recovered["report"]["last_frame"]["quality"])
        self.assertEqual(0, recovered["report"]["last_frame"]["revision"])
        self.assertEqual([], recovered["page_errors"])
        self.assertIsNone(self.report["no_gpu_only"]["renderer_error"])
        self.assertEqual([], self.report["no_gpu_only"]["errors"])
        for name in self.report["directed_captures"]:
            capture = self.output / name
            self.assertTrue(capture.is_file(), name)
            self.assertGreater(capture.stat().st_size, 500, name)


@unittest.skipUnless(shutil.which("xvfb-run") and shutil.which("import"), "REAL TK REGRESSION SKIP: installed Xvfb and ImageMagick are required")
class NativeEntryRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="t305-native-entry-regression-")
        cls.output = Path(cls.temp.name)
        home = cls.output / "home"
        home.mkdir()
        authority = cls.output / "Xauthority.native-test"
        authority.touch(mode=0o600, exist_ok=False)
        environment = dict(os.environ)
        environment["HOME"] = str(home)
        environment["XAUTHORITY"] = str(authority)
        # Preserve the caller's DISPLAY. Only xvfb-run assigns a fresh display to its child.
        cls.completed = execute_report([
            "xvfb-run", "-d", "-w", "1",
            "-e", str(cls.output / "xvfb-native.log"),
            "-f", str(authority),
            "-s", "-screen 0 1920x1200x24",
            sys.executable, "-B", str(NATIVE_CHECK), "--output-root", str(cls.output),
        ], cls.output, timeout=180, environment=environment)
        cls.report = json.loads((cls.output / "native-runtime.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_real_tk_entry_letters_numbers_edits_and_run_preserve_then_apply_state(self):
        regression = self.report["entry_regression"]
        before = regression["before"]
        self.assertEqual(("service", "detail", 4), (before["view"], before["quality"], before["revision"]))
        self.assertEqual(before, regression["after_typing"]["state"])
        self.assertEqual("quality 1", regression["after_typing"]["text"])
        self.assertEqual(regression["trace_events_before_explicit_run"], regression["after_typing"]["trace_length"])
        self.assertTrue(regression["unchanged_while_typing"])
        self.assertEqual(True, regression["scene_actions_unchanged_until_run"])
        self.assertEqual(["r", "1", "2", "3", "+", "-"], regression["literal_shortcut_text_verified"])
        self.assertIn("Home", regression["editing_keys_verified"])
        self.assertIn("End", regression["editing_keys_verified"])
        self.assertIn("Delete", regression["editing_keys_verified"])
        self.assertIn("BackSpace", regression["editing_keys_verified"])
        self.assertIn("space", regression["editing_keys_verified"])
        after_run = regression["after_explicit_run"]["state"]
        self.assertEqual(("service", "draft", 5), (after_run["view"], after_run["quality"], after_run["revision"]))
        after_right = regression["after_right_command"]["state"]
        self.assertEqual(40, after_right["camera"]["yaw"])
        self.assertEqual(6, after_right["revision"])
        outside = regression["final_outside_shortcuts"]
        self.assertEqual(("overview", "detail", 3), (outside["view"], outside["quality"], outside["revision"]))
        self.assertEqual("key_orbit", outside["last_action"])
        self.assertEqual(16, self.report["recorded_trace_equivalence"]["input_event_count"])
        self.assertTrue(self.report["recorded_trace_equivalence"]["identical_normalized_states"])
        self.assertEqual(3, len(self.report["captures"]))
        self.assertTrue((self.output / regression["directed_capture"]).is_file())


if __name__ == "__main__":
    unittest.main()
