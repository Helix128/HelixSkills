import os
import re
import shutil
import subprocess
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


if __name__ == "__main__":
    unittest.main()
