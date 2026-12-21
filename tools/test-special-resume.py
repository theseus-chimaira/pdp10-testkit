#!/usr/bin/env python3
"""Resume integration checks with tiny host fixtures, never guest tests."""
import csv
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SpecialResumeTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix='special-resume-')
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        (self.root / 'tools').mkdir()
        (self.root / 'manifests').mkdir()
        shutil.copy(ROOT / 'run-special-tests.sh', self.root)
        shutil.copy(ROOT / 'tools/run-special-tests.py', self.root / 'tools')
        self.rows = [dict(id=name, group='validation', path=name + '.sh',
                          enabled='manual') for name in ('one', 'two', 'three')]
        self.write_registry()
        self.write_contract()
        child = self.root / 'run-misc-tests.sh'
        child.write_text('''#!/usr/bin/env python3
import os
import signal
import sys
name = sys.argv[2]
with open('calls', 'a') as stream:
    stream.write(name + '\\n')
if name == os.environ.get('INTERRUPT_ID'):
    os.kill(os.getppid(), signal.SIGINT)
sys.exit(1 if name == os.environ.get('FAIL_ID') else 0)
''')
        child.chmod(0o755)

    def write_contract(self):
        with (self.root / 'manifests/reviewed-manual-roots.tsv').open('w') as stream:
            writer = csv.DictWriter(stream, fieldnames=('id', 'group', 'path'),
                                    delimiter='\t', extrasaction='ignore')
            writer.writeheader()
            writer.writerows(self.rows)

    def write_registry(self):
        with (self.root / 'SPECIAL_TESTS.tsv').open('w') as stream:
            writer = csv.DictWriter(stream, fieldnames=('id', 'group', 'path', 'enabled'),
                                    delimiter='\t')
            writer.writeheader()
            writer.writerows(self.rows)

    def run_cli(self, *args, **env):
        return subprocess.run([str(self.root / 'run-special-tests.sh'), *args],
                              cwd=self.root, text=True, capture_output=True,
                              env=dict(os.environ, TMPDIR=str(self.root), **env))

    def calls(self):
        path = self.root / 'calls'
        result = path.read_text().splitlines() if path.exists() else []
        path.unlink(missing_ok=True)
        return result

    def test_interruption_preserves_passes_and_retries_failed_and_unfinished(self):
        first = self.run_cli('run-all', FAIL_ID='two', INTERRUPT_ID='three')
        self.assertNotEqual(first.returncode, 0)
        self.assertEqual(self.calls(), ['one', 'two', 'three'])
        resumed = self.run_cli('run-all', '--resume')
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(self.calls(), ['two', 'three'])
        self.assertEqual(self.run_cli('run-all', '--resume').returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_fresh_run_discards_previous_passes_before_interruption(self):
        self.assertEqual(self.run_cli('run-all').returncode, 0)
        self.calls()
        self.assertNotEqual(self.run_cli('run-all', INTERRUPT_ID='one').returncode, 0)
        self.assertEqual(self.calls(), ['one'])
        self.assertEqual(self.run_cli('run-all', '--resume').returncode, 0)
        self.assertEqual(self.calls(), ['one', 'two', 'three'])

    def test_missing_state_and_custom_state_file(self):
        state = self.root / 'custom/state.json'
        result = self.run_cli('run-all', '--resume', '--state-file', str(state))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(state.is_file())
        self.assertEqual(self.calls(), ['one', 'two', 'three'])
        self.assertEqual(self.run_cli('run-all', '--resume', '--state-file',
                                     str(state)).returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_failed_resume_remains_failure_until_retried_successfully(self):
        self.assertEqual(self.run_cli('run-all', FAIL_ID='two').returncode, 1)
        self.assertEqual(self.calls(), ['one', 'two', 'three'])
        self.assertEqual(self.run_cli('run-all', '--resume', FAIL_ID='two').returncode, 1)
        self.assertEqual(self.calls(), ['two'])
        self.assertEqual(self.run_cli('run-all', '--resume').returncode, 0)
        self.assertEqual(self.calls(), ['two'])

    def test_changed_registration_retries_previous_pass(self):
        self.assertEqual(self.run_cli('run-all').returncode, 0)
        self.calls()
        self.rows[0]['path'] = 'updated.sh'
        self.write_registry()
        self.write_contract()
        self.assertEqual(self.run_cli('run-all', '--resume').returncode, 0)
        self.assertEqual(self.calls(), ['one'])

    def test_resume_still_checks_reviewed_roots(self):
        self.assertEqual(self.run_cli('run-all').returncode, 0)
        self.calls()
        self.rows[0]['path'] = 'unreviewed.sh'
        self.write_registry()
        result = self.run_cli('run-all', '--resume')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('differs from reviewed contract', result.stderr)
        self.assertEqual(self.calls(), [])

    def test_invalid_options_and_corrupt_state_launch_nothing(self):
        for args in [('list', '--resume'), ('run', 'one', '--resume'),
                     ('run-all', '--sources-only', '--resume'),
                     ('run-all', '--sources-only', '--state-file', 'unused')]:
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args).returncode, 2)
                self.assertEqual(self.calls(), [])
        state = self.root / 'bad.json'
        for content in ('{', '[]', '{"version": 99, "passed": {}}',
                        '{"version": 1, "passed": []}'):
            state.write_text(content)
            result = self.run_cli('run-all', '--resume', '--state-file', str(state))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('state', result.stderr.lower())
            self.assertEqual(self.calls(), [])


if __name__ == '__main__':
    unittest.main()
