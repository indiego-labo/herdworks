import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

from herdworks.runs import ROOT, git


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / "source"
        self.repo.mkdir()
        for name in ("install.sh", ".gitignore"):
            shutil.copy(ROOT / name, self.repo / name)
        for name in ("bin", "herdworks"):
            shutil.copytree(ROOT / name, self.repo / name)
        (self.repo / "templates").mkdir()
        self.template = self.repo / "templates/example.md"
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Fixture")
        git(self.repo, "config", "user.email", "test@example.invalid")
        self.first = self.release("first")
        git(self.repo, "switch", "-c", "preview")

        self.prefix = self.root / "installed Herdworks"
        self.bindir = self.root / "custom commands"
        self.home = self.root / "home"
        stubs = self.root / "stubs"
        stubs.mkdir()
        for tool, output in (("uv", sys.executable), ("opencode", "2.0.0"), ("hc", "hc fixture"),
                             ("gh", "gh fixture")):
            stub = stubs / tool
            stub.write_text(f"#!/bin/sh\nprintf '%s\\n' {shlex.quote(output)}\n")
            stub.chmod(0o755)
        self.env = {
            "HOME": str(self.home),
            "PATH": f"{stubs}:{os.environ['PATH']}",
            "HW_HOME": str(self.home / "state"),
            "HW_PREFIX": str(self.prefix),
            "HW_NO_MODIFY_PATH": "1",
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self.installed_template = self.home / "config/herdr-core/templates/example.md"

    def release(self, content):
        self.template.write_text(content + "\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "test: publish fixture")
        return git(self.repo, "rev-parse", "HEAD")

    def installer(self, initial=False):
        env = self.env.copy()
        if initial:
            env.update(HW_REPO=str(self.repo), HW_BIN=str(self.bindir), HW_REF="preview")
        return subprocess.run(["bash"], input=(ROOT / "install.sh").read_text(), cwd=self.root,
                              env=env, text=True, capture_output=True)

    def update(self, *args):
        return subprocess.run([self.bindir / "hw", "update", *args], cwd=self.root,
                              env=self.env, text=True, capture_output=True)

    def check_result(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_installer_and_command_update_the_same_custom_install(self):
        self.check_result(self.installer(initial=True))
        state = Path(self.env["HW_HOME"])
        project = state / "projects/demo"
        project.mkdir(parents=True)
        (project / "project.json").write_text("{}\n")
        (state / "config.json").write_text('{"codex_home":"agent history"}\n')

        second = self.release("second")
        self.check_result(self.installer())
        self.assertEqual(git(self.prefix, "rev-parse", "HEAD"), second)
        self.assertEqual(self.installed_template.read_text(), "second\n")

        third = self.release("third")
        self.check_result(self.update())
        self.assertEqual(git(self.prefix, "rev-parse", "HEAD"), third)
        self.assertEqual(self.installed_template.read_text(), "third\n")
        self.assertEqual((state / "config.json").read_text(), '{"codex_home":"agent history"}\n')
        self.assertEqual((project / "project.json").read_text(), "{}\n")
        self.assertFalse((self.home / ".local/bin/hw").exists())
        current = self.update()
        self.check_result(current)
        self.assertIn("already at", current.stdout)

    def test_installer_upgrades_legacy_default_install(self):
        self.bindir = self.home / ".local/bin"
        self.check_result(self.installer(initial=True))
        (self.prefix / ".hw-install").unlink()
        git(self.repo, "switch", "main")
        second = self.release("second")

        self.check_result(self.installer())
        self.assertEqual(git(self.prefix, "rev-parse", "HEAD"), second)
        self.assertEqual(self.installed_template.read_text(), "second\n")
        self.check_result(self.update("preview"))
        self.assertEqual(git(self.prefix, "rev-parse", "HEAD"), self.first)

    def test_failed_template_update_keeps_previous_checkout_and_launcher(self):
        self.check_result(self.installer(initial=True))
        self.release("second")
        self.installed_template.write_text("user edit\n")
        launcher = (self.bindir / "hw").read_bytes()

        result = self.update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("refusing to overwrite template", result.stderr)
        self.assertEqual(git(self.prefix, "rev-parse", "HEAD"), self.first)
        self.assertEqual(self.installed_template.read_text(), "user edit\n")
        self.assertEqual((self.bindir / "hw").read_bytes(), launcher)
        self.assertFalse(self.prefix.with_name(self.prefix.name + ".install-lock").exists())
