#!/usr/bin/env python3
"""Exercise alternating graph ownership across the KGEN static pool boundary."""
import os
from pathlib import Path
import tempfile
from importlib.util import spec_from_file_location, module_from_spec

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location('pool_helpers', ROOT/'tools/test-kcc-consolidation-v67b.py')
helpers = module_from_spec(spec)
spec.loader.exec_module(helpers)
run = helpers.run
PREFIX = helpers.PREFIX


def fixture():
    # Volatile loads keep the tree sizes distinct in both optimization modes.
    lines = ['static volatile int x = 1;', 'static const char *s = "pool";']
    for i in range(1, 21):
        lines.append('static int large%d(void) { return %s; }' %
                     (i, ' + '.join(['x'] * i)))
        lines.append('static int small%d(void) { return s[0] + %d; }' % (i, i))
    lines += ['static int edge32(void) { return ~(' + ' + '.join(['x'] * 8) + '); }',
              'static int edge33(void) { return -(~(' + ' + '.join(['x'] * 8) + ')); }',
              'int main(void) {',
              '    if (edge32() != -9 || edge33() != 9) return 21;']
    for i in range(1, 21):
        lines.append("    if (large%d() != %d || small%d() != 'p' + %d) return %d;" %
                     (i, i, i, i, i))
    lines += ['    return 0;', '}']
    return '\n'.join(lines) + '\n'


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-static-pool-v67c.', dir=tmp) as path:
        root = Path(path)
        phase_dir = os.environ.get('KCC_PHASE_BIN')
        phases = Path(phase_dir) if phase_dir else root/'phases'
        if not phase_dir:
            phases.mkdir()
            spec = spec_from_file_location('frame', ROOT/'tools/test-kcc-frame-split-v66w.py')
            mod = module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.build_phases(phases)
        baseline = os.environ.get('KCC_BASE_PHASE_BIN')
        count = identities = 0
        for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
            for mode in ('-O', '-n'):
                work = root/(cpu+mode)
                work.mkdir()
                (work/'probe.c').write_text(fixture())
                flags = ['-Pgnu99', mode, '-x='+cpu, '-m=gas']
                (work/'probe.kpt').write_bytes(run([phases/'kcpp', *flags, 'probe.c'], work))
                run([phases/'kparse', *flags, '-S', 'probe.kpt', '-o', 'probe.kir'], work)
                sizes = [w[3] for _, _, kind, w in helpers.words((work/'probe.kir').read_bytes(), 9)
                         if kind == 1]
                assert 32 in sizes and 33 in sizes, sizes
                assert any(a > 32 >= b > 0 for a, b in zip(sizes, sizes[1:])), sizes
                assert any(0 < a <= 32 < b for a, b in zip(sizes, sizes[1:])), sizes
                run([phases/'kgen', *flags, '-S', 'probe.kir', '-o', 'probe.kp'], work)
                run([phases/'kopt', 'probe.kp', '-o', 'probe.s'], work)
                if baseline:
                    base = Path(baseline)
                    run([base/'kgen', *flags, '-S', 'probe.kir', '-o', 'base.kp'], work)
                    run([base/'kopt', 'base.kp', '-o', 'base.s'], work)
                    assert (work/'probe.s').read_bytes() == (work/'base.s').read_bytes()
                    identities += 1
                run([PREFIX/'bin/p10run', '--machine', cpu, '--mode', 'deposit',
                     '--start', '1000', '--exec-mode', 'step', '--step-limit', '100000000',
                     '--timeout', '60', '--workdir', work/'guest', '--name', 'static-pool',
                     '--expect', '__test_exit=0', ROOT/'support/crt0-upstream-v1.s',
                     work/'probe.s'], work)
                count += 1
                print('PASS', cpu, mode, 'graphs', sizes, flush=True)
        print(count, 'semantic executions;', identities, 'assembly identities')


if __name__ == '__main__':
    main()
