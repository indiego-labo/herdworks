import shlex
import subprocess
from unittest.mock import patch

from herdworks.runs import append_event, git
from herdworks.spawn import spawn
from tests.support import RunCase


class HookTests(RunCase):
    def test_builder_hook_cannot_run_during_verifier_setup(self):
        marker = self.root / 'hook-ran.txt'
        (self.notes / 'intent.md').write_text('Check exact CLI output')
        append_event(self.path, dict(event='session', role='coordinator', name='hw-unit-coord', address='t1'))

        def launch(**kwargs):
            name = kwargs['name']
            return dict(name=name, address=name, first_message={'sent': True})

        with patch('herdworks.hc.launch', side_effect=launch), patch('herdworks.hc.get', return_value={'state': 'finished'}):
            spawn(self.path, 'build')
            worktree = self.path / 'build-1/wt'
            hook = self.repo / '.git/hooks/post-checkout'
            hook.write_text('#!/bin/sh\nprintf "hook ran" > ' + shlex.quote(str(marker)) + '\n')
            hook.chmod(0o755)
            git(worktree, 'config', 'core.hooksPath', str(hook.parent))
            git(worktree, 'commit', '--allow-empty', '-m', 'test: plant checkout hook')
            commit = git(worktree, 'rev-parse', 'HEAD')
            (worktree.parent / 'report.md').write_text(f'READY {commit}\n')

            control = self.root / 'control-wt'
            subprocess.run(['git', '-C', str(self.repo), 'worktree', 'add', '--detach',
                            str(control), commit], check=True, capture_output=True, text=True)
            self.assertEqual(marker.read_text(), 'hook ran')
            marker.unlink()
            git(self.repo, 'worktree', 'remove', control)
            spawn(self.path, 'verify')

        self.assertTrue((self.path / 'verify-1/wt/.git').exists())
        self.assertFalse(marker.exists(), 'Herdworks verifier setup executed the project checkout hook')
