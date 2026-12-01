#!/usr/bin/env python3
"""Exercise compact KGEN type/lvalue, wide-value and ABI argument paths."""
import os
import re
from pathlib import Path
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

from importlib.util import spec_from_file_location, module_from_spec

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / 'tests/semantic/regression'
P10RUN = Path(os.environ['PDP10_PREFIX']) / 'bin/p10run'
FIXTURES = (
    'kcc-register-preinc-value-v59p.c',
    'kcc-byteptr-register-minus-v66v.c',
    'kcc-bool-field-storage-v66h.c',
    'kcc-wide-field-boundaries-v61i.c',
    'kcc-packed-tag-layout-v61j.c',
    'kcc-byte-cast-packed-v62g.c',
    'kcc-vla-parameter-bounds-v61w.c',
    'kcc-wide-compare-resident-v66b.c',
    'call_args_nested.c',
    'call_many_args.c',
    'byte_short_arg_sidefx_more.c',
    'kcc-oldstyle-argument-abi-v61l.c',
)


def run(args, cwd):
    p = subprocess.run(list(map(str, args)), cwd=cwd,
                       capture_output=True, timeout=90)
    assert p.returncode == 0, (args, p.stderr.decode(errors="replace"))
    return p.stdout


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-generator-compact-v66y.', dir=tmp) as path:
        root = Path(path)
        phase_dir = os.environ.get('KCC_PHASE_BIN')
        if phase_dir:
            phases = Path(phase_dir)
        else:
            phases = root / 'phases'
            phases.mkdir()
            spec = spec_from_file_location('frame', ROOT / 'tools/test-kcc-frame-split-v66w.py')
            module = module_from_spec(spec)
            spec.loader.exec_module(module)
            module.build_phases(phases)
        baseline = os.environ.get('KCC_BASE_PHASE_BIN')
        jobs = [(fixture, cpu, mode) for fixture in FIXTURES
                for cpu in ('pdp6', 'ka10', 'ki10', 'ks10')
                for mode in ('-O', '-n')]

        def check(job):
            fixture, cpu, mode = job
            work = root / (Path(fixture).stem + '-' + cpu + mode)
            work.mkdir()
            text = (REG / fixture).read_text()
            # Preserve the included codegen bodies in the standalone probe.
            text = re.sub(r'#include "../../codegen/kcc-ported/([^"]+)"',
                          lambda m: (ROOT / 'tests/codegen/kcc-ported' / m[1]).read_text(),
                          text)
            (work / 'probe.c').write_text(text)
            flags = ['-Pgnu99', mode, '-x=' + cpu, '-m=gas']
            (work / 'probe.kpt').write_bytes(run([phases / 'kcpp', *flags, 'probe.c'], work))
            run([phases / 'kparse', *flags, '-S', 'probe.kpt', '-o', 'probe.kir'], work)
            run([phases / 'kgen', *flags, '-S', 'probe.kir', '-o', 'probe.kp'], work)
            run([phases / 'kopt', 'probe.kp', '-o', 'probe.s'], work)
            if baseline:
                base = Path(baseline)
                run([base / 'kgen', *flags, '-S', 'probe.kir', '-o', 'base.kp'], work)
                run([base / 'kopt', 'base.kp', '-o', 'base.s'], work)
                assert (work / 'probe.s').read_bytes() == (work / 'base.s').read_bytes(), job
            crt = 'crt0.s' if 'volatile int __test_exit;' in text else 'crt0-upstream-v1.s'
            run([P10RUN, '--machine', cpu, '--mode', 'deposit', '--start', '1000',
                 '--exec-mode', 'step', '--step-limit', '100000000', '--timeout', '35',
                 '--workdir', work / 'guest', '--name', 'compact',
                 '--expect', '__test_exit=0', ROOT / 'support' / crt,
                 work / 'probe.s', ROOT / 'support/exit-v1.s',
                 ROOT / 'support/abort-v1.s'], work)
            print('PASS', fixture, cpu, mode, flush=True)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(check, jobs))
        print(len(jobs), 'semantic executions;',
              len(jobs) if baseline else 0, 'baseline assembly identities PASS')


if __name__ == '__main__':
    main()
