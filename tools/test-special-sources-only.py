#!/usr/bin/env python3
"""Exercise both standalone dispatchers without an installed guest runtime."""
import csv
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMPILER = '''#!/usr/bin/env python3
import os
from pathlib import Path
import sys
args = sys.argv[1:]
assert '-S' in args, args
with open(os.environ['COMPILER_CALLS'], 'a') as log:
    log.write(repr(args) + '\\n')
if os.environ.get('REJECT_SOURCE'):
    sys.exit(1)
Path(args[args.index('-o') + 1]).write_text('main: HALT\\n')
'''
FORBIDDEN = '''#!/bin/sh
echo unexpected execution >> "$EXECUTION_CALLS"
exit 99
'''


class SpecialSourcesTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix='p10-special-sources-')
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)
        self.prefix = self.base / 'prefix'
        (self.prefix / 'bin').mkdir(parents=True)
        for name, body in [('kcc', COMPILER), ('pdp10-dec-none-gcc', COMPILER),
                           ('p10run', FORBIDDEN), ('cc', FORBIDDEN)]:
            path = self.prefix / 'bin' / name
            path.write_text(body)
            path.chmod(0o755)
        self.out = self.base / 'sources'
        self.env = dict(os.environ, PDP10_PREFIX=str(self.prefix), TMPDIR=str(self.base),
                        COMPILER_CALLS=str(self.base / 'compiler-calls'),
                        EXECUTION_CALLS=str(self.base / 'execution-calls'),
                        CC=str(self.prefix / 'bin/cc'),
                        PDP6_AAP_ROOT=str(self.base / 'no-emulator-source'),
                        PATH=str(self.prefix / 'bin') + os.pathsep + os.environ['PATH'])

    def run_cli(self, runner, *args, expected=0):
        completed = subprocess.run([str(ROOT / runner), *args,
                                    '--sources-only', '--out-dir', str(self.out)],
                                   cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(completed.returncode, expected,
                         completed.stdout + completed.stderr)
        self.assertFalse((self.base / 'execution-calls').exists())
        return completed

    def manifest(self):
        with (self.out / 'manifest.tsv').open() as stream:
            return list(csv.DictReader(stream, delimiter='\t'))

    def run_source_cli(self, *args, expected=0):
        completed = subprocess.run(
            [str(ROOT / 'run-source-tests.sh'), '--out-dir', str(self.out), *args],
            cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(completed.returncode, expected, completed.stdout + completed.stderr)
        self.assertFalse((self.base / 'execution-calls').exists())
        with (self.out / 'standalone/manifest.tsv').open() as stream:
            return list(csv.DictReader(stream, delimiter='\t'))

    def test_source_runner_exports_misc_and_special_with_original_profiles(self):
        rows = self.run_source_cli('--project', 'misc,special',
                                   '--source', 'misc/kcc-dimode-storage-v1',
                                   '--source', 'special/kcc-pdp6-rounded-fp-boundaries-v2')
        self.assertEqual({r['id']: (r['scope'], r['asm_count']) for r in rows}, {
            'kcc-dimode-storage-v1': ('misc', '4'),
            'kcc-pdp6-rounded-fp-boundaries-v2': ('special', '2')})
        calls = (self.base / 'compiler-calls').read_text().splitlines()
        self.assertEqual(len(calls), 6)
        self.assertTrue(all("'-x=pdp6'" in call for call in calls))
        self.assertEqual(sum("'-n'" in call for call in calls), 3)
        for row in rows:
            target = Path(row['output'])
            self.assertTrue((target / 'command.json').is_file())
            self.assertIn('-S', (target / 'generation.log').read_text())

    def test_source_runner_resumes_and_retries_missing_or_failed_exports(self):
        args = ('--project', 'special', '--source',
                'special/gcc-packed-halfword-readback-v1')
        first, = self.run_source_cli(*args)
        self.assertEqual(len((self.base / 'compiler-calls').read_text().splitlines()), 4)
        resumed, = self.run_source_cli(*args, '--resume')
        self.assertEqual(resumed['output'], first['output'])
        self.assertEqual(len((self.base / 'compiler-calls').read_text().splitlines()), 4)
        next(Path(first['output']).glob('*.s')).unlink()
        retried, = self.run_source_cli(*args, '--resume')
        self.assertNotEqual(retried['output'], first['output'])
        self.assertEqual(len((self.base / 'compiler-calls').read_text().splitlines()), 8)
        self.env['REJECT_SOURCE'] = '1'
        failed, = self.run_source_cli(*args, '--resume', expected=1)
        self.assertEqual(failed['status'], 'failed')
        self.assertNotEqual(failed['output'], retried['output'])
        self.env.pop('REJECT_SOURCE')
        recovered, = self.run_source_cli(*args, '--resume')
        self.assertEqual(recovered['status'], 'generated')
        self.assertNotEqual(recovered['output'], retried['output'])

    def test_source_runner_exports_fixed_words_and_skips_unadapted_roots(self):
        rows = self.run_source_cli('--project', 'misc', '--source',
                                   'misc/aap-batch-byte-access', '--source',
                                   'misc/kcc-adjbp-runtime-signed-v1')
        by_id = {row['id']: row for row in rows}
        self.assertEqual(by_id['kcc-adjbp-runtime-signed-v1']['status'], 'skipped')
        generated = by_id['aap-batch-byte-access']
        self.assertEqual(generated['asm_count'], '100')
        self.assertIn('.org 01000', (Path(generated['output']) / 'ldc3-01.s').read_text())
        self.assertFalse((self.base / 'compiler-calls').exists())

    def test_misc_compiles_all_profiles_and_retains_outputs(self):
        self.run_cli('run-misc-tests.sh', 'run-id', 'kcc-dimode-storage-v1')
        row, = self.manifest()
        self.assertEqual(row['status'], 'generated')
        self.assertEqual(row['asm_count'], '4')
        self.assertEqual(len(list(Path(row['output']).glob('*.s'))), 4)
        calls = (self.base / 'compiler-calls').read_text().splitlines()
        self.assertEqual(len(calls), 4)
        self.assertEqual(sum("'-n'" in call for call in calls), 2)

    def test_special_manual_and_misc_manual_gate(self):
        test_id = 'kcc-pdp6-rounded-fp-boundaries-v2'
        self.run_cli('run-misc-tests.sh', 'run-id', test_id, expected=2)
        self.assertFalse((self.base / 'compiler-calls').exists())
        self.run_cli('run-special-tests.sh', 'run', test_id)
        row, = self.manifest()
        self.assertEqual(row['asm_count'], '2')
        self.run_cli('run-misc-tests.sh', 'run-id', test_id, '--manual')
        self.assertEqual(self.manifest()[0]['status'], 'generated')

    def test_batch_exports_without_building_or_running_apr(self):
        self.run_cli('run-misc-tests.sh', 'run-id', 'aap-batch-byte-access')
        row, = self.manifest()
        self.assertEqual(row['asm_count'], '100')
        asm = Path(row['output']) / 'ldc3-01.s'
        self.assertIn('.org 01000\nstart:\n', asm.read_text())
        self.assertIn('.word 0254200000000', asm.read_text())
        self.assertFalse((self.base / 'compiler-calls').exists())

    def test_suite_skips_unadapted_roots(self):
        self.run_cli('run-misc-tests.sh', 'validation')
        rows = self.manifest()
        self.assertTrue(any(r['status'] == 'generated' for r in rows))
        self.assertTrue(any(r['status'] == 'skipped' for r in rows))
        self.assertFalse(any(r['status'] == 'failed' for r in rows))
        self.run_cli('run-misc-tests.sh', 'run-id', 'kcc-adjbp-runtime-signed-v1',
                     expected=2)
        row, = self.manifest()
        self.assertEqual(row['status'], 'skipped')

    def test_failure_does_not_reuse_old_sources(self):
        self.run_cli('run-special-tests.sh', 'run', 'gcc-packed-halfword-readback-v1')
        previous = self.manifest()[0]['output']
        self.env['REJECT_SOURCE'] = '1'
        self.run_cli('run-special-tests.sh', 'run', 'gcc-packed-halfword-readback-v1',
                     expected=1)
        row, = self.manifest()
        self.assertEqual(row['status'], 'failed')
        self.assertNotEqual(row['output'], previous)
        self.assertEqual(row['asm_count'], '0')
        self.assertTrue((Path(row['output']) / 'generation.log').is_file())

    def test_special_aggregate_generates_adapted_current_roots_only(self):
        self.run_cli('run-special-tests.sh', 'run-all')
        rows = self.manifest()
        generated = {r['id'] for r in rows if r['status'] == 'generated'}
        self.assertEqual(generated, {'kcc-pdp6-rounded-fp-boundaries-v2',
                                     'gcc-packed-halfword-readback-v1'})
        self.assertTrue(any(r['status'] == 'skipped' for r in rows))
        self.assertFalse(any(r['status'] == 'failed' for r in rows))


if __name__ == '__main__':
    unittest.main()
