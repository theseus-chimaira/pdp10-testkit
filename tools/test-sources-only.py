#!/usr/bin/env python3
"""Exercise source-only CLI execution with compilers and no runtime tools."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'tests/semantic/abi/varargs.c'
FAKE_COMPILER = '''#!/usr/bin/env python3
import os
from pathlib import Path
import sys
args = sys.argv[1:]
assert '-S' in args, args
with open(os.environ['COMPILER_CALLS'], 'a') as log:
    log.write(repr(args) + '\\n')
if os.environ.get('REJECT_SOURCE'):
    print('input.c:1: error: rejected test source', file=sys.stderr)
    sys.exit(1)
output = Path(args[args.index('-o') + 1]) if '-o' in args else Path('unit.s')
output.write_text('main: HALT\\n')
'''


class SourcesOnlyTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='p10-sources-only-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        prefix = self.base / 'prefix'
        (prefix / 'bin').mkdir(parents=True)
        for name in ('kcc', 'pdp10-dec-none-gcc'):
            path = prefix / 'bin' / name
            path.write_text(FAKE_COMPILER)
            path.chmod(0o755)
        self.calls = self.base / 'calls'
        self.env = dict(os.environ, PDP10_PREFIX=str(prefix),
                        COMPILER_CALLS=str(self.calls))
        self.out = self.base / 'output-sources-v1'

    def run_cli(self, *extra, source=SOURCE, compiler='gcc', opt='o0',
                family='base', expected=0):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'tools/run-tests.py'),
             '--sources-only', '--compiler', compiler, '--family', family,
             '--cpu', 'pdp6', '--opt', opt, '--source', source,
             '--out-dir', str(self.base / 'output'), *extra],
            cwd=ROOT, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def test_companions_parallel_restart_and_missing_artifact(self):
        self.run_cli('-j2')
        statuses = list(self.out.glob('cells/*/status'))
        self.assertEqual(len(statuses), 2)
        for path in statuses:
            self.assertIn('status=compile_only\n', path.read_text())
            self.assertIn('kind=sources\n', path.read_text())
            self.assertNotIn('runtime_library', path.read_text())
            self.assertTrue((path.parent / 'asm/companion.s').is_file())
        self.assertEqual(len(self.calls.read_text().splitlines()), 4)
        self.assertIn('-mlong-long-71bit', self.calls.read_text())
        self.run_cli('-j2')
        self.assertEqual(len(self.calls.read_text().splitlines()), 4)
        (statuses[0].parent / 'asm/companion.s').unlink()
        self.run_cli()
        self.assertEqual(len(self.calls.read_text().splitlines()), 6)
        self.assertFalse((self.base / 'output').exists())

    def test_standalone_assembly_needs_no_compiler(self):
        source = next(line.split('\t')[0] for line in
                      (ROOT / 'COMPILER_MATRIX.tsv').read_text().splitlines()
                      if '\tsemantic-assembly\t' in line)
        self.run_cli(source=source, compiler='asm', opt='all', family='native')
        assembly = list(self.out.glob('cells/*/asm/*.s'))
        self.assertTrue(assembly)
        self.assertEqual(assembly[0].read_bytes(), (ROOT / source).read_bytes())
        self.assertFalse(self.calls.exists())

    def test_compiler_failure_is_not_source_success(self):
        self.env['REJECT_SOURCE'] = '1'
        self.run_cli(expected=1)
        self.assertIn('compile_fail', (self.out / 'failures.tsv').read_text())

    def test_codegen_only_produces_source(self):
        self.run_cli(source='tests/codegen/pattern/test_and_skip.c')
        statuses = list(self.out.glob('cells/*/status'))
        self.assertEqual(len(statuses), 1)
        self.assertIn('status=compile_only\n', statuses[0].read_text())
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)

    def test_negative_inputs_are_not_scheduled(self):
        self.env['REJECT_SOURCE'] = '1'
        self.run_cli(source='tests/negative/upstream-gcc/gcc-dg-noncompile/20000901-1.c')
        self.assertFalse(list(self.out.glob('cells/*/status')))
        self.assertFalse(self.calls.exists())
        self.assertIn('negative_tests=0\n', (self.out / 'summary.txt').read_text())

    def test_declared_invalid_codegen_inputs_are_not_scheduled(self):
        cases = [('tests/codegen/kcc-ported/invalid-subscript-recovery-negative.c', 'gcc', 'o0'),
                 ('tests/codegen/kcc-ported/compound-literals-bad-file-negative.c', 'kcc', 'opt')]
        for source, compiler, opt in cases:
            self.run_cli(source=source, compiler=compiler, opt=opt, family='native')
            self.assertFalse(list(self.out.glob('cells/*/status')))
            self.assertFalse(self.calls.exists())

    def test_list_reset_and_incompatible_options(self):
        self.run_cli('--list-only')
        self.assertFalse(self.calls.exists())
        self.run_cli()
        self.run_cli('--reset')
        self.assertFalse(list(self.out.glob('cells/*/status')))
        self.run_cli('--emulator', 'simh', expected=2)


if __name__ == '__main__':
    unittest.main()
