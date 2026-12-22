#!/usr/bin/env python3
"""Check the project-source runner's matrix and failure reporting via its CLI."""

import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FAKE = '''#!/usr/bin/env python3
import os
from pathlib import Path
import signal
import sys
assert '-S' in sys.argv
with open(os.environ['COMPILER_CALLS'], 'a') as stream:
    stream.write('compile\\n')
if Path(sys.argv[-1]).name == 'bad.c':
    print('compile rejected', file=sys.stderr)
    sys.exit(1)
if Path(sys.argv[-1]).name == os.environ.get('INTERRUPT_SOURCE'):
    os.kill(os.getppid(), signal.SIGKILL)
    sys.exit(0)
# GCC places its input before -o; KCC places it last.
output = Path(sys.argv[sys.argv.index('-o') + 1]) if '-o' in sys.argv else Path('unit.s')
output.write_text(' HALT\\n')
'''


class SourceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='p10-project-sources-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.repos = self.base / 'repos'
        for project in ('kcc', 'das', 'daimos-tools', 'DAIMOS'):
            path = self.repos / project
            path.mkdir(parents=True)
            subprocess.run(['git', 'init', '-q', str(path)], check=True)
            name = {'das': 'das.c', 'daimos-tools': 'sixmd-desc.c'}.get(project, 'unit.c')
            (path / name).write_text('int unit(void) { return 1; }\n')
            (path / 'ignored.c').write_text('generated, untracked\n')
            subprocess.run(['git', '-C', str(path), 'add', name], check=True)
        prefix = self.base / 'prefix'
        (prefix / 'bin').mkdir(parents=True)
        for name in ('kcc', 'pdp10-dec-none-gcc'):
            path = prefix / 'bin' / name
            path.write_text(FAKE)
            path.chmod(0o755)
        self.env = dict(os.environ, PDP10_PREFIX=str(prefix),
                        COMPILER_CALLS=str(self.base / 'calls'))
        self.out = self.base / 'workdir'

    def run_cli(self, *args, expected=0, env=None):
        result = subprocess.run(
            [str(ROOT / 'run-source-tests.sh'), '--repos-root', str(self.repos),
             '--out-dir', str(self.out), '--project',
             'kcc,das,pdp10-tools,DAIMOS', *args],
            env=self.env if env is None else env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def rows(self):
        with (self.out / 'results.tsv').open() as stream:
            return list(csv.DictReader(stream, delimiter='\t'))

    def calls(self):
        path = self.base / 'calls'
        calls = path.read_text().splitlines() if path.exists() else []
        path.unlink(missing_ok=True)
        return calls

    def test_resume_reuses_passes_and_retries_failures(self):
        bad = self.repos / 'kcc/bad.c'
        bad.write_text('broken\n')
        subprocess.run(['git', '-C', str(bad.parent), 'add', 'bad.c'], check=True)
        args = ('--project', 'kcc', '--compiler', 'kcc', '--cpu', 'pdp6', '--opt', 'opt')
        self.run_cli(*args, expected=1)
        self.assertEqual(len(self.calls()), 2)
        self.run_cli(*args, '--resume', expected=1)
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(len(self.rows()), 2)
        self.assertEqual({row['status'] for row in self.rows()}, {'pass', 'fail'})

    def test_resume_imports_legacy_results_and_retries_missing_assembly(self):
        args = ('--project', 'kcc', '--compiler', 'kcc', '--cpu', 'pdp6')
        self.run_cli(*args)
        self.assertEqual(len(self.calls()), 2)
        for path in self.out.rglob('status.json'):
            path.unlink()
        self.run_cli(*args, '--resume')
        self.assertEqual(self.calls(), [])
        (self.out / self.rows()[0]['assembly']).unlink()
        self.run_cli(*args, '--resume')
        self.assertEqual(len(self.calls()), 1)
        self.assertTrue(all((self.out / row['assembly']).stat().st_size
                            for row in self.rows()))

    def test_checkpoints_survive_missing_report_and_source_changes(self):
        args = ('--project', 'kcc', '--compiler', 'kcc', '--cpu', 'pdp6', '--opt', 'opt')
        self.run_cli(*args)
        self.calls()
        (self.out / 'results.tsv').unlink()
        self.run_cli(*args, '--resume')
        self.assertEqual(self.calls(), [])
        asm = self.out / self.rows()[0]['assembly']
        stamp = asm.stat().st_mtime_ns + 1_000_000_000
        os.utime(self.repos / 'kcc/unit.c', ns=(stamp, stamp))
        self.run_cli(*args, '--resume')
        self.assertEqual(len(self.calls()), 1)

    def test_changed_command_retries_pass_and_plain_run_starts_fresh(self):
        args = ('--project', 'kcc', '--compiler', 'kcc', '--cpu', 'pdp6', '--opt', 'opt')
        self.run_cli(*args)
        self.calls()
        include = self.base / 'new-headers'
        include.mkdir()
        env = dict(self.env, KCC_INCLUDE_DIR=str(include))
        self.run_cli(*args, '--resume', env=env)
        self.assertEqual(len(self.calls()), 1)
        self.run_cli(*args, env=env)
        self.assertEqual(len(self.calls()), 1)

    def test_interruption_preserves_completed_cells(self):
        source = self.repos / 'kcc/zz-interrupt.c'
        source.write_text('int interrupted;\n')
        subprocess.run(['git', '-C', str(source.parent), 'add', source.name], check=True)
        args = ('--project', 'kcc', '--compiler', 'kcc', '--cpu', 'pdp6', '--opt', 'opt')
        self.run_cli(*args, env=dict(self.env, INTERRUPT_SOURCE=source.name), expected=-9)
        self.assertEqual(len(self.calls()), 2)
        self.run_cli(*args, '--resume')
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(len(self.rows()), 2)
        self.assertEqual({row['status'] for row in self.rows()}, {'pass'})

    def test_corrupt_checkpoint_retries_without_legacy_fallback(self):
        args = ('--project', 'kcc', '--compiler', 'kcc', '--cpu', 'pdp6', '--opt', 'opt')
        self.run_cli(*args)
        self.calls()
        next(self.out.rglob('status.json')).write_text('{')
        self.run_cli(*args, '--resume')
        self.assertEqual(len(self.calls()), 1)

    def test_inventory_and_both_compiler_matrices(self):
        env = dict(self.env)
        env.pop('PDP10_PREFIX')
        listing = self.run_cli('--list-only', env=env)
        self.assertEqual(len(listing.stdout.splitlines()), 97)
        self.assertFalse(self.out.exists())
        self.run_cli('-j4')
        rows = self.rows()
        self.assertEqual(len(rows), 96)
        self.assertEqual({r['status'] for r in rows}, {'pass'})
        self.assertEqual({r['cpu'] for r in rows}, {'pdp6', 'ka10', 'ki10', 'ks10'})
        for row in rows:
            self.assertTrue((self.out / row['assembly']).is_file())
            self.assertTrue((self.out / row['command']).is_file())

    def test_default_inventory_includes_misc_and_special_without_tools(self):
        env = dict(self.env)
        env.pop('PDP10_PREFIX')
        result = self.run_cli('--project', 'all', '--list-only', env=env)
        rows = list(csv.DictReader(result.stdout.splitlines(), delimiter='\t'))
        self.assertEqual(sum(row['project'] in ('kcc', 'das', 'pdp10-tools', 'DAIMOS')
                             for row in rows), 96)
        keys = [(row['project'], row['source']) for row in rows
                if row['project'] in ('misc', 'special')]
        self.assertIn(('misc', 'kcc-dimode-storage-v1'), keys)
        self.assertIn(('special', 'kcc-pdp6-rounded-fp-boundaries-v2'), keys)
        self.assertEqual(len(keys), len(set(keys)))
        self.assertFalse(self.out.exists())

    def test_host_only_sources_are_excluded_but_native_shared_sources_remain(self):
        excluded = [('das', 'dxrcheck.c'), ('daimos-tools', 'img2dpic.c'),
                    ('DAIMOS', 'tools/host/probe.c'),
                    ('DAIMOS', 'userland/makedepend/probe.c')]
        for project, name in excluded + [('daimos-tools', 'native/ovlpack_io.c')]:
            path = self.repos / project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('int extra;\n')
            subprocess.run(['git', '-C', str(self.repos / project), 'add', name], check=True)
        result = self.run_cli('--list-only')
        rows = list(csv.DictReader(result.stdout.splitlines(), delimiter='\t'))
        selected = {(row['project'], row['source']) for row in rows}
        for project, name in excluded:
            key = ('pdp10-tools' if project == 'daimos-tools' else project, name)
            self.assertNotIn(key, selected)
        self.assertIn(('pdp10-tools', 'sixmd-desc.c'), selected)
        self.assertIn(('pdp10-tools', 'native/ovlpack_io.c'), selected)
        result = self.run_cli('--source', 'pdp10-tools/img2dpic.c', expected=2)
        self.assertIn('host-only', result.stderr)
        (self.repos / 'DAIMOS/userland/toolchain').mkdir(parents=True)
        self.run_cli('--source', 'pdp10-tools/native/ovlpack_io.c',
                     '--compiler', 'gcc', '--cpu', 'pdp6', '--opt', 'o0')
        row, = self.rows()
        command = json.loads((self.out / row['command']).read_text())['argv']
        self.assertIn('-DOVLPACK_NATIVE=1', command)
        self.assertIn('-I' + str(self.repos / 'DAIMOS/userland/toolchain'), command)

    def test_native_source_build_options_are_preserved(self):
        (self.repos / 'DAIMOS/VERSION').write_text('2.7\n')
        cases = [
            ('system/kernel/boot/kinit_diag.c', ['-DDAIMON_VERSION_TEXT="V2.7  "',
                                                '-DPROC_BOOT_USERS=1']),
            ('system/kernel/proc/proc_pure_ram.c', ['-DDAIMOS_SWAPLESS_PURE_RAM=1']),
            ('userland/dsh/dsh_interactive_overlay.c', ['-DDSH_MINIMAL_PROFILE=1',
                                                      '-DDSH_ENABLE_EDITOR=0',
                                                      '-DDSH_ENABLE_COMPLETION=0']),
            ('userland/exec/native_tools.c', ['-DNATIVE_TOOL=NATIVE_TR']),
        ]
        for name, required in cases:
            path = self.repos / 'DAIMOS' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('int native_input;\n')
            subprocess.run(['git', '-C', str(self.repos / 'DAIMOS'), 'add', name], check=True)
            self.run_cli('--source', 'DAIMOS/' + name, '--compiler', 'gcc',
                         '--cpu', 'pdp6', '--opt', 'o0')
            row, = self.rows()
            command = json.loads((self.out / row['command']).read_text())['argv']
            for flag in required:
                self.assertIn(flag, command)

    def test_project_and_export_inputs_run_together(self):
        self.run_cli('--project', 'all', '--source', 'kcc/unit.c',
                     '--source', 'misc/kcc-dimode-storage-v1',
                     '--source', 'special/gcc-packed-halfword-readback-v1',
                     '--compiler', 'gcc', '--cpu', 'pdp6', '--opt', 'o0')
        self.assertEqual(len(self.rows()), 1)
        self.assertEqual(self.rows()[0]['compiler'], 'gcc')
        with (self.out / 'standalone/manifest.tsv').open() as stream:
            exports = list(csv.DictReader(stream, delimiter='\t'))
        self.assertEqual({row['id']: row['asm_count'] for row in exports}, {
            'kcc-dimode-storage-v1': '4', 'gcc-packed-halfword-readback-v1': '4'})
        self.assertEqual({row['status'] for row in exports}, {'generated'})

    def test_project_failure_does_not_prevent_exports(self):
        bad = self.repos / 'kcc/bad.c'
        bad.write_text('broken\n')
        subprocess.run(['git', '-C', str(bad.parent), 'add', 'bad.c'], check=True)
        self.run_cli('--project', 'all', '--source', 'kcc/bad.c',
                     '--source', 'special/kcc-pdp6-rounded-fp-boundaries-v2',
                     '--compiler', 'kcc', '--cpu', 'pdp6', '--opt', 'opt', expected=1)
        self.assertEqual(self.rows()[0]['status'], 'fail')
        with (self.out / 'standalone/manifest.tsv').open() as stream:
            row, = csv.DictReader(stream, delimiter='\t')
        self.assertEqual(row['status'], 'generated')

    def test_failure_does_not_stop_sweep_or_keep_stale_assembly(self):
        path = self.repos / 'kcc/bad.c'
        path.write_text('broken\n')
        subprocess.run(['git', '-C', str(path.parent), 'add', 'bad.c'], check=True)
        stale = self.out / 'kcc/bad.c/kcc/pdp6/opt/unit.s'
        stale.parent.mkdir(parents=True)
        stale.write_text('stale\n')
        self.run_cli('--project', 'kcc', '--compiler', 'kcc', '--cpu', 'pdp6',
                     '--opt', 'opt', expected=1)
        self.assertEqual({r['status'] for r in self.rows()}, {'pass', 'fail'})
        self.assertFalse(stale.exists())

    def test_compiler_header_paths_are_separate(self):
        for compiler in ('kcc', 'gcc'):
            path = self.repos / 'kcc/self/include'
            path.mkdir(parents=True, exist_ok=True)
            # A deliberately incompatible header must never enter GCC's
            # include chain merely because the source project is KCC.
            (path / 'limits.h').write_text('#define CHAR_BIT 8\n')
            target = self.base / (compiler + '-headers')
            target.mkdir()
            env = dict(self.env, **{compiler.upper() + '_INCLUDE_DIR': str(target)})
            self.run_cli('--project', 'kcc', '--compiler', compiler,
                         '--cpu', 'pdp6', '--opt', 'opt' if compiler == 'kcc' else 'o0',
                         env=env)
            row = self.rows()[0]
            argv = json.loads((self.out / row['command']).read_text())['argv']
            self.assertIn('-I' + str(target), argv)
            self.assertNotIn('-I' + str(path), argv)
            self.assertNotIn('-I' + str(self.base / 'prefix/include'), argv)
            self.assertIn('-I' + str(ROOT / 'support' / compiler), argv)

    def test_existing_library_headers_are_shared_without_compiler_type_headers(self):
        includes = self.repos / 'kcc/self/include'
        (includes / 'sys').mkdir(parents=True)
        (includes / 'stdio.h').write_text(
            '#include <stddef.h>\n#include <stdarg.h>\n'
            'typedef int FILE;\nextern FILE *stdout;\n'
            'int fprintf(FILE *, const char *, ...);\n')
        (includes / 'time.h').write_text('typedef long time_t;\n')
        (includes / 'sys/types.h').write_text('#include <stddef.h>\n')
        (includes / 'sys/stat.h').write_text(
            '#include <time.h>\nstruct stat { long st_size; time_t st_mtime; };\n')
        for name in ('limits.h', 'stdarg.h', 'stddef.h'):
            (includes / name).write_text('#error compiler-specific header leaked\n')
        self.run_cli('--project', 'kcc', '--cpu', 'pdp6')
        shared = self.out / 'shared-include'
        for name in ('stdio.h', 'time.h', 'sys/types.h', 'sys/stat.h'):
            self.assertTrue((shared / name).is_file(), 'shared header missing: ' + name)
            self.assertTrue((shared / name).samefile(includes / name))
        for row in self.rows():
            command = json.loads((self.out / row['command']).read_text())
            self.assertIn('-I' + str(shared), command['argv'])
            self.assertNotIn('-I' + str(includes), command['argv'])
        host_cc = shutil.which('cc')
        if host_cc:
            probe = self.base / 'headers.c'
            probe.write_text('#include <stdio.h>\n#include <sys/stat.h>\n'
                             '#include <limits.h>\n'
                             'int probe(FILE *f, struct stat *s, va_list ap) {\n'
                             'return fprintf(f, "%ld", s->st_mtime) + CHAR_BIT; }\n')
            subprocess.run([host_cc, '-std=c99', '-Werror', '-fsyntax-only',
                            '-I' + str(shared), str(probe)], check=True)
        self.calls()
        self.run_cli('--project', 'kcc', '--cpu', 'pdp6', '--resume')
        self.assertEqual(self.calls(), [])
        (includes / 'stdio.h').write_text((includes / 'stdio.h').read_text() + '\n')
        self.run_cli('--project', 'kcc', '--cpu', 'pdp6', '--resume')
        self.assertEqual(len(self.calls()), 6)

    def test_reject_empty_and_unknown_selections(self):
        self.run_cli('--compiler', 'gcc', '--opt', 'noopt', expected=2)
        self.run_cli('--source', 'kcc/absent.c', expected=2)


if __name__ == '__main__':
    unittest.main()
