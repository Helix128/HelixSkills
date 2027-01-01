"""Real T305 regression tests for pending views, renderer failure and Tk text entry."""

import json
import os
import signal
import time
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


def process_group_members(pgid):
    """Inspect only our own process group; zombies are not live work."""
    completed = subprocess.run(
        ["ps", "--no-headers", "--sid", str(pgid), "-o", "pid=,pgid=,stat=,args="],
        capture_output=True, text=True, timeout=3, check=False,
    )
    if completed.returncode != 0 and (completed.stdout.strip() or completed.stderr.strip()):
        raise RuntimeError(f"unable to inspect process group {pgid}: {completed.stderr}")
    members = []
    for line in completed.stdout.splitlines():
        fields = line.strip().split(None, 3)
        if len(fields) == 4:
            # `--sid` selects the private session; verify PGID defensively too.
            if int(fields[1]) == pgid:
                members.append({"pid": int(fields[0]), "state": fields[2], "args": fields[3]})
    return members


def live_process_group_members(pgid):
    return [member for member in process_group_members(pgid) if not member["state"].startswith("Z")]


def execute_report(command, output, timeout=240, environment=None, observer=None, cleanup_wait=1.0):
    """Run a report command and reap its complete fresh process session on every exit."""
    if timeout <= 0 or cleanup_wait <= 0:
        raise ValueError("timeout and cleanup_wait must be positive")
    process = subprocess.Popen(
        command, cwd=output, env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True,
    )
    pgid = process.pid  # start_new_session guarantees a private PGID/SID owned by this call.
    launch = {"pid": process.pid, "pgid": pgid, "sid": os.getsid(process.pid)}
    if launch["pgid"] != process.pid or launch["sid"] != process.pid:
        os.kill(process.pid, signal.SIGKILL)
        process.wait(timeout=cleanup_wait)
        raise RuntimeError(f"fresh subprocess did not own its session: {launch}")
    def signal_and_wait(signum):
        # The session was created here and cannot be a caller/shared GUI group.
        if process.poll() is None:
            try:
                actual_pgid = os.getpgid(process.pid)
            except ProcessLookupError:
                actual_pgid = None
            if actual_pgid is not None and actual_pgid != pgid:
                raise RuntimeError(f"child PGID changed unexpectedly: {process.pid}/{pgid}")
        try:
            os.killpg(pgid, signum)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + cleanup_wait
        while time.monotonic() < deadline:
            if not live_process_group_members(pgid):
                return True
            time.sleep(0.01)
        return not live_process_group_members(pgid)

    def reap_group():
        cleanup = {"event": "reaped", **launch, "signals": [], "live_before": live_process_group_members(pgid)}
        if process.poll() is not None and not cleanup["live_before"]:
            cleanup["members"] = []
            if observer:
                observer(cleanup)
            return
        if signal_and_wait(signal.SIGTERM):
            cleanup["signals"].append("SIGTERM")
        elif signal_and_wait(signal.SIGKILL):
            cleanup["signals"].append("SIGKILL")
        else:
            raise RuntimeError(f"process group still alive after bounded SIGTERM/SIGKILL: {live_process_group_members(pgid)}")
        cleanup["members"] = live_process_group_members(pgid)
        if observer:
            observer(cleanup)
        if cleanup["members"]:
            raise RuntimeError(f"active process group remains: {cleanup['members']}")

    def close_streams():
        for stream in (process.stdout, process.stderr):
            if stream and not stream.closed:
                stream.close()
        if process.poll() is None:
            try:
                process.wait(timeout=cleanup_wait)
            except subprocess.TimeoutExpired:
                try:
                    os.kill(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=cleanup_wait)

    try:
        if observer:
            observer({"event": "started", **launch})
        stdout, stderr = process.communicate(timeout=timeout)
        # A normal wrapper exit is not sufficient: descendants may retain fds or live on.
        reap_group()
        close_streams()
        if process.returncode:
            raise AssertionError(f"real directed check failed ({process.returncode}):\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")
        return subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)
    except subprocess.TimeoutExpired as expired:
        # Preserve TimeoutExpired, but only after the entire fresh session is dead.
        try:
            reap_group()
        finally:
            close_streams()
        expired.add_note(f"Complete private session reaped: pid/pgid/sid={process.pid}.")
        raise
    except BaseException:
        # Missing binaries, startup errors, assertions and every other failure also reap.
        try:
            if process.poll() is None:
                reap_group()
        finally:
            close_streams()
        raise


@unittest.skipUnless(shutil.which("chromium") and shutil.which("chromedriver"), "REAL WEBGL REGRESSION SKIP: matching local Chromium/ChromeDriver and real WebGL2 are required")
class BrowserRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="t305-browser-regression-")
        cls.output = Path(cls.temp.name)
        try:
            cls.completed = execute_report([
                sys.executable, "-B", str(BROWSER_CHECK), "--regressions-only", "--output-root", str(cls.output)
            ], cls.output)
            cls.report = json.loads((cls.output / "regression.json").read_text(encoding="utf-8"))
        except BaseException:
            cls.temp.cleanup()
            raise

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
        try:
            cls.completed = execute_report([
                "xvfb-run", "-d", "-w", "1",
                "-e", str(cls.output / "xvfb-native.log"),
                "-f", str(authority),
                "-s", "-screen 0 1920x1200x24",
                sys.executable, "-B", str(NATIVE_CHECK), "--output-root", str(cls.output),
            ], cls.output, timeout=180, environment=environment)
            cls.report = json.loads((cls.output / "native-runtime.json").read_text(encoding="utf-8"))
        except BaseException:
            cls.temp.cleanup()
            raise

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


@unittest.skipUnless(shutil.which("xvfb-run") and shutil.which("import"), "REAL PROCESS LIFECYCLE SKIP: installed Xvfb and ImageMagick are required")
class LifecycleCleanupTests(unittest.TestCase):
    start_timeout = 0.45
    reap_timeout = 0.2

    def lifecycle_launch(self, root, child, startup_wait=1):
        root = Path(root)
        home = root / "home"
        home.mkdir()
        authority = root / "Xauthority.lifecycle"
        authority.touch(mode=0o600)
        environment = dict(os.environ)
        environment["HOME"] = str(home)
        environment["XAUTHORITY"] = str(authority)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        command = [
            "xvfb-run", "-d", "-w", str(startup_wait),
            "-e", str(root / "xvfb-lifecycle.log"), "-f", str(authority),
            "-s", "-screen 0 1920x1200x24",
            sys.executable, "-B", "-c", child,
        ]
        return command, environment, authority

    def assert_group_reaped(self, events, expected_signals):
        self.assertGreaterEqual(len(events), 2, events)
        start, reaped = events[0], events[-1]
        self.assertEqual("started", start["event"])
        self.assertEqual("reaped", reaped["event"])
        self.assertEqual(start["pid"], start["pgid"])
        self.assertEqual(start["pid"], start["sid"])
        self.assertEqual(reaped["pgid"], start["pgid"])
        self.assertTrue(live_process_group_members(start["pgid"]) == [], reaped)
        for field in expected_signals:
            self.assertIn(field, reaped["signals"], reaped)
        return reaped

    def test_timeout_after_real_tk_child_reaps_whole_group(self):
        events = []
        with tempfile.TemporaryDirectory(prefix="t305-lifecycle-child-") as directory:
            ready = Path(directory) / "tk-child-ready.json"
            command, environment, authority = self.lifecycle_launch(
                directory,
                "import json,pathlib,tkinter as tk,time;root=tk.Tk();root.update();pathlib.Path(" + repr(str(ready)) + ").write_text(json.dumps({'ready':True}));time.sleep(600)",
            )

            def observe_child(event):
                events.append(event)
                if event["event"] != "started":
                    return
                deadline = time.monotonic() + 4
                while time.monotonic() < deadline and not ready.exists():
                    time.sleep(0.01)
                if not ready.exists():
                    raise subprocess.TimeoutExpired(command, 4)

            with self.assertRaises(subprocess.TimeoutExpired):
                execute_report(command, directory, timeout=self.start_timeout,
                               environment=environment, observer=observe_child,
                               cleanup_wait=self.reap_timeout)
            self.assert_group_reaped(events, ["SIGTERM"])
            self.assertTrue(any("time.sleep(600)" in member["args"] for event in events for member in event.get("live_before", [])), events)
        self.assertFalse(Path(directory).exists(), "temporary/auth directory was removed only after process-group reap")

    def test_pre_start_timeout_reaps_wrapper_and_any_server(self):
        events = []
        with tempfile.TemporaryDirectory(prefix="t305-lifecycle-prestart-") as directory:
            # Long wrapper wait creates the pre-start phase without holding the test open.
            command, environment, authority = self.lifecycle_launch(directory, "pass", startup_wait=600)
            with self.assertRaises(subprocess.TimeoutExpired):
                execute_report(command, directory, timeout=self.start_timeout,
                               environment=environment, observer=events.append,
                               cleanup_wait=self.reap_timeout)
            reaped = self.assert_group_reaped(events, ["SIGTERM"])
            self.assertTrue(reaped["live_before"], events)
        self.assertFalse(Path(directory).exists(), "pre-start auth directory remains after the bounded group reap")

    def test_normal_exit_still_cleans_group_and_temporary_state(self):
        events = []
        with tempfile.TemporaryDirectory(prefix="t305-lifecycle-normal-") as directory:
            command, environment, authority = self.lifecycle_launch(directory, "print('normal-exit')")
            completed = execute_report(command, directory, timeout=15,
                                       environment=environment, observer=events.append,
                                       cleanup_wait=self.reap_timeout)
            self.assertEqual(0, completed.returncode)
            self.assertEqual("normal-exit\n", completed.stdout)
            self.assertEqual("", completed.stderr)
            reaped = self.assert_group_reaped(events, [])
            self.assertTrue(reaped["members"] == [], reaped)
        self.assertFalse(Path(directory).exists())


if __name__ == "__main__":
    unittest.main()
