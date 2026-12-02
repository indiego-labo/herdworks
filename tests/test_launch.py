import json
import os
from pathlib import Path
import subprocess
import sys
from tests.support import RunCase

ROOT = Path(__file__).resolve().parents[1]


class LaunchTests(RunCase):
    def fake(self, name):
        folder = self.root / "fake-bin"
        folder.mkdir(exist_ok=True)
        script = folder / name
        script.write_text(f"#!{sys.executable}\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\n")
        script.chmod(0o755)
        return dict(os.environ, PATH=str(folder) + os.pathsep + os.environ["PATH"])

    def test_sessions_inherit_only_allowlisted_environment_names(self):
        env = self.fake("codex")
        env.update(SOME_API_KEY="synthetic", HW_SECRET="synthetic", UNRELATED_SETTING="synthetic",
                   HW_HOME=str(self.home), CODEX_HOME=str(self.root / "codex"),
                   HC_SESSION="scratch", XDG_CONFIG_HOME=str(self.root / "config"))
        script = Path(env["PATH"].split(os.pathsep)[0]) / "codex"
        script.write_text(f"#!{sys.executable}\nimport json,os\nprint(json.dumps(sorted(os.environ)))\n")
        for mode in ("coordinator", "worker", "verify"):
            with self.subTest(mode=mode):
                result = subprocess.run([str(ROOT / "bin/hw-codex"), mode], cwd=self.repo,
                                        env=env, capture_output=True, text=True, check=True)
                names = json.loads(result.stdout)
                for required in ("HOME", "PATH", "HC_SESSION", "XDG_CONFIG_HOME", "HW_HOME", "CODEX_HOME", "TMPDIR", "TMPPREFIX"):
                    self.assertIn(required, names)
                for secret in ("SOME_API_KEY", "HW_SECRET", "UNRELATED_SETTING"):
                    self.assertNotIn(secret, names)

    def test_launch_isolates_codex_history_using_machine_config(self):
        env = self.fake("codex")
        env.update(HW_HOME=str(self.root / "other-hw"),
                   CODEX_HOME=str(self.root / "desktop-codex"),
                   CODEX_SQLITE_HOME=str(self.root / "desktop-sqlite"))
        stub = Path(env["PATH"].split(os.pathsep)[0]) / "codex"
        stub.write_text(f"#!{sys.executable}\nimport json,os,sys\n"
                        "print(json.dumps([os.environ['CODEX_HOME'], sys.argv[1:]]))\n")

        modes = (("coordinator", self.project / "coordinator", "codex-home"),
                 ("worker", self.path / "build-1/wt", "custom-codex"),
                 ("verify", self.path / "evidence-1/work", "custom-codex"))
        for mode, cwd, relative in modes:
            with self.subTest(mode=mode):
                cwd.mkdir(parents=True, exist_ok=True)
                if mode == "worker":
                    (self.home / "config.json").write_text('{"codex_home": "custom-codex"}')
                result = subprocess.run([str(ROOT / "bin/hw-codex"), mode], cwd=cwd,
                                        env=env, capture_output=True, text=True, check=True)
                worker_home, args = json.loads(result.stdout)
                self.assertEqual(worker_home, str(self.home / relative))
                self.assertTrue(Path(worker_home).is_dir())
                self.assertIn(f"sqlite_home={json.dumps(worker_home)}", args)

    def test_worker_uses_proven_approval_and_trust_contract(self):
        env = self.fake("codex")
        result = subprocess.run([str(ROOT / "bin/hw-codex"), "worker"], cwd=self.repo,
                                env=env, capture_output=True, text=True, check=True)
        args = json.loads(result.stdout)
        self.assertIn("--approve-for-me", args)
        self.assertNotIn("-s", args)
        self.assertNotIn("--sandbox", args)
        self.assertIn("--no-daemon", args)
        self.assertIn("check_for_update_on_startup=false", args)
        self.assertIn(str(self.root), args)
        self.assertIn('projects={' + json.dumps(str(self.repo)) + '={trust_level="trusted"}}', args)

    def test_no_codex_session_may_write_the_project_inbox(self):
        """A `hw run` task takes its answers from the Project's inbox.jsonl, so no session's sandbox may reach it."""
        env = self.fake("codex")
        inbox = self.project / "inbox.jsonl"
        places = [("coordinator", self.project / "coordinator"), ("worker", self.path / "build-1/wt"),
                  ("verify", self.path / "verify-1/wt"), ("verify", self.path / "evidence-1/work")]
        for mode, cwd in places:
            with self.subTest(mode=mode, cwd=cwd.name):
                cwd.mkdir(parents=True, exist_ok=True)
                result = subprocess.run([str(ROOT / "bin/hw-codex"), mode], cwd=cwd, env=env, capture_output=True, text=True, check=True)
                args = json.loads(result.stdout)
                writable = [cwd] + [Path(args[index + 1]) for index, word in enumerate(args) if word == "--add-dir"]
                self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", args)
                self.assertEqual([str(root) for root in writable if inbox.is_relative_to(root)], [])
                self.assertIn(cwd.parent if mode != "coordinator" else cwd, writable)

    def test_coordinator_cannot_request_wider_access(self):
        env = self.fake("codex")
        result = subprocess.run([str(ROOT / "bin/hw-codex"), "coordinator"], cwd=self.repo,
                                env=env, capture_output=True, text=True, check=True)
        args = json.loads(result.stdout)
        self.assertEqual(args[args.index("-a") + 1], "never")
        self.assertEqual(args[args.index("-s") + 1], "workspace-write")
        self.assertNotIn("--approve-for-me", args)
        self.assertNotIn(str(self.root), args)
        self.assertIn("sandbox_workspace_write.network_access=true", args)

    def test_both_modes_exclude_shared_temporary_roots_and_supply_private_tmpdir(self):
        env = self.fake("codex")
        script = Path(env["PATH"].split(os.pathsep)[0]) / "codex"
        script.write_text(
            f"#!{sys.executable}\nimport json,os,sys,tempfile\n"
            "with tempfile.NamedTemporaryFile() as temporary:\n"
            " print(json.dumps({'args': sys.argv[1:], 'tmpdir': os.environ['TMPDIR'],\n"
            "                   'tmpprefix': os.environ['TMPPREFIX'], 'file': temporary.name}))\n")
        for mode in ("coordinator", "worker", "verify"):
            with self.subTest(mode=mode):
                result = subprocess.run([str(ROOT / "bin/hw-codex"), mode], cwd=self.repo,
                                        env=env, capture_output=True, text=True, check=True)
                launch = json.loads(result.stdout)
                self.assertIn("sandbox_workspace_write.exclude_slash_tmp=true", launch["args"])
                self.assertIn("sandbox_workspace_write.exclude_tmpdir_env_var=true", launch["args"])
                expected = (self.repo if mode == "coordinator" else self.root) / ".tmp"
                self.assertEqual(Path(launch["tmpdir"]), expected)
                self.assertEqual(Path(launch["tmpprefix"]), expected / "zsh")
                self.assertEqual(Path(launch["file"]).parent, expected)

    def test_all_forwarded_commands_cross_hc_with_caller_identity(self):
        env = self.fake("hc")
        env.update(HW_HC_HOP="1", HC_TERMINAL_ID="t-caller")
        for command in (["install"], ["up", "unit"], ["spawn", "unit", "HE-1", "build"], ["probe", "unit", "HE-1"], ["gate", "unit", "HE-1"], ["reap", "unit", "HE-1"], ["tasks", "unit"], ["pr", "unit", "HE-1"]):
            with self.subTest(command=command):
                result = subprocess.run([str(ROOT / "bin/hw"), *command], env=env,
                                        capture_output=True, text=True, check=True)
                args = json.loads(result.stdout)
                self.assertEqual(args[:5], ["exec", "--", "env", "-u", "HW_HC_HOP"])
                self.assertIn("HW_CALLER_TERMINAL=t-caller", args)
                self.assertIn(f"HW_HOME={self.home}", args)
                self.assertEqual(args[-len(command):], command)

    def test_verifier_has_network_and_only_session_write_access(self):
        env = self.fake("codex")
        result = subprocess.run([str(ROOT / "bin/hw-codex"), "verify"], cwd=self.repo,
                                env=env, capture_output=True, text=True, check=True)
        args = json.loads(result.stdout)
        self.assertEqual(args[args.index("-a") + 1], "never")
        self.assertEqual(args[args.index("-s") + 1], "workspace-write")
        self.assertIn("sandbox_workspace_write.network_access=true", args)
        self.assertEqual(args[args.index("--add-dir") + 1], str(self.root))
        self.assertNotIn("--approve-for-me", args)

    def test_coordinator_trusts_its_folder_outside_git(self):
        env = self.fake("codex")
        cwd = self.root / "outside-project/coordinator"
        cwd.mkdir(parents=True)
        result = subprocess.run([str(ROOT / "bin/hw-codex"), "coordinator"], cwd=cwd,
                                env=env, capture_output=True, text=True, check=True)
        args = json.loads(result.stdout)
        self.assertIn('projects={' + json.dumps(str(cwd)) + '={trust_level="trusted"}}', args)
        self.assertTrue((cwd / ".tmp").is_dir())

    def test_coordinator_adapter_enables_factory_hop(self):
        env = self.fake("codex")
        script = Path(env["PATH"].split(os.pathsep)[0]) / "codex"
        script.write_text(f"#!{sys.executable}\nimport os\nprint(os.environ.get('HW_HC_HOP', ''))\n")
        result = subprocess.run([str(ROOT / "bin/hw-codex"), "coordinator"], cwd=self.repo,
                                env=env, capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "1")
