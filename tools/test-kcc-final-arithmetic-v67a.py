#!/usr/bin/env python3
"""Check finalized power-of-two and pair-store records and wide subtraction."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from importlib.util import spec_from_file_location, module_from_spec

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / 'tests/semantic/regression'
PREFIX = Path(os.environ['PDP10_PREFIX'])
FIXTURES = ('kcc-wide-power2-v66b.c', 'kcc-wide-identity-v66b.c',
            'kcc-wide-subtract-high-v67a.c', 'kcc-wide-runtime-array-v60y.c')


def run(args, cwd, ok=True):
    p = subprocess.run(list(map(str, args)), cwd=cwd,
                       capture_output=True, timeout=100)
    assert (p.returncode == 0) == ok, (
        args, p.returncode, p.stdout[-1000:], p.stderr[-1000:])
    return p.stdout


def records(data):
    assert data[:7] == b'KPCODED'
    assert int.from_bytes(data[7:12], 'big') == 33
    pos = 37
    while pos < len(data):
        kind = int.from_bytes(data[pos:pos+5], 'big')
        count = int.from_bytes(data[pos+5:pos+10], 'big')
        start = pos + 10
        pos = start + count*5
        assert pos <= len(data)
        if kind == 22 and count:
            w = [int.from_bytes(data[i:i+5], 'big') for i in range(start, pos, 5)]
            if w[0] in (40, 41):
                yield start, w


def check_wire(data, phases, work, mode):
    seen = set()
    rejected = 0
    for pos, w in records(data):
        if w[0] == 40:
            assert mode == '-O' and len(w) == 6
            key = (w[0], w[5], w[3] >= 35)
            mutations = ((1,0), (2,w[1]), (3,0), (3,71),
                         (4,1<<35), (5,4))
            if w[5] & 1:
                mutations += ((3,34), (4,1))
        else:
            assert len(w) == 4
            key = (w[0],)
            mutations = ((1,0), (2,w[1]), (3,w[2]), (3,0o16))
        if key in seen:
            continue
        seen.add(key)
        for field, value in mutations:
            i = pos + field*5
            bad = data[:i] + value.to_bytes(5, 'big') + data[i+5:]
            (work / 'bad.kp').write_bytes(bad)
            run([phases/'kopt', 'bad.kp', '-o', 'bad.s'], work, False)
            rejected += 1
    if seen:
        (work/'bad.kp').write_bytes(data[:7] + (32).to_bytes(5,'big') + data[12:])
        run([phases/'kopt', 'bad.kp', '-o', 'bad.s'], work, False)
        rejected += 1
    return seen, rejected


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-final-arithmetic-v67a.', dir=tmp) as path:
        root = Path(path)
        phase_dir = os.environ.get('KCC_PHASE_BIN')
        phases = Path(phase_dir) if phase_dir else root/'phases'
        if not phase_dir:
            phases.mkdir()
            spec = spec_from_file_location('frame', ROOT/'tools/test-kcc-frame-split-v66w.py')
            module = module_from_spec(spec)
            spec.loader.exec_module(module)
            module.build_phases(phases)
        baseline = os.environ.get('KCC_BASE_PHASE_BIN')
        jobs = [(fixture, cpu, mode) for fixture in FIXTURES
                for cpu in ('pdp6','ka10','ki10','ks10') for mode in ('-O','-n')]

        def check(job):
            fixture,cpu,mode = job
            work = root/(Path(fixture).stem + cpu + mode)
            work.mkdir()
            src = (REG/fixture).read_text()
            src = re.sub(r'#include "../../codegen/kcc-ported/([^"]+)"',
                         lambda m:(ROOT/'tests/codegen/kcc-ported'/m[1]).read_text(),src)
            (work/'probe.c').write_text(src)
            flags = ['-Pgnu99', mode, '-x='+cpu, '-m=gas']
            (work/'probe.kpt').write_bytes(run([phases/'kcpp',*flags,'probe.c'],work))
            run([phases/'kparse',*flags,'-S','probe.kpt','-o','probe.kir'],work)
            run([phases/'kgen',*flags,'-S','probe.kir','-o','probe.kp'],work)
            run([phases/'kopt','probe.kp','-o','probe.s'],work)
            seen,rejected = check_wire((work/'probe.kp').read_bytes(),phases,work,mode)
            identity = 0
            if baseline:
                base = Path(baseline)
                run([base/'kgen',*flags,'-S','probe.kir','-o','base.kp'],work)
                run([base/'kopt','base.kp','-o','base.s'],work)
                # The current consumer must still accept the original v32.
                run([phases/'kopt','base.kp','-o','compat.s'],work)
                assert (work/'base.s').read_bytes() == (work/'compat.s').read_bytes(),job
                if fixture != 'kcc-wide-subtract-high-v67a.c':
                    assert (work/'probe.s').read_bytes() == (work/'base.s').read_bytes(),job
                    identity = 1
            run([PREFIX/'bin/p10run','--machine',cpu,'--mode','deposit',
                 '--start','1000','--exec-mode','step','--step-limit','100000000',
                 '--timeout','60','--workdir',work/'guest','--name','arith',
                 '--expect','__test_exit=0',ROOT/'support/crt0-upstream-v1.s',
                 work/'probe.s',PREFIX/'lib/kcc/kccrt-dimode-div.s'],work)
            print('PASS',fixture,cpu,mode,seen,rejected,flush=True)
            return seen,rejected,identity

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(check,jobs))
        seen = set().union(*(r[0] for r in results))
        required = {(40,0,False),(40,0,True),(40,2,False),(40,2,True),
                    (40,1,True),(40,3,True),(41,)}
        assert required <= seen, seen
        print(len(jobs),'semantic executions;',sum(r[1] for r in results),
              'malformed streams rejected;',sum(r[2] for r in results),
              'unchanged assembly identities PASS')


if __name__ == '__main__':
    main()
