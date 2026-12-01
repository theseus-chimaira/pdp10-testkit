#!/usr/bin/env python3
"""Execute real fixed-frame save/restore records on each target CPU."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
P10RUN = Path(os.environ['PDP10_PREFIX']) / 'bin/p10run'
REG = ROOT / 'tests/semantic/regression'
FIXTURES = (REG / 'kcc-preserved-blt-v65x.c',
            REG / 'kcc-tail-shared-epilogue-v49a.c',
            REG / 'kcc-vla-parameter-bounds-v61w.c',
            ROOT / 'misc/validation/kcc-abi-tail-v64p/fixture-v64p.c')


def run(args, work, success=True):
    p = subprocess.run(list(map(str, args)), cwd=work,
                       capture_output=True, timeout=60)
    assert (p.returncode == 0) == success, (args, p.stdout, p.stderr)
    return p.stdout


def build_phases(work):
    source = Path(os.environ.get('KCC_SOURCE', Path.home() / 'git/kcc')).resolve()
    fix = ROOT / 'misc/kcc-regression'
    harness = (fix / 'kcc-phase-byte-identity-20261006.sh').read_text()
    def build(pair):
        kind, phase = pair
        files = shlex.split(re.search('^' + kind + "_src='(.*)'$", harness, re.M)[1])
        name = 'kcpp' if kind == 'cpp' else kind
        subprocess.run([os.environ.get('HOSTCC', 'cc'), '-std=c99',
                        '-funsigned-char', '-O2', '-DHOST_DAIMOS=1',
                        '-DHOST_UNIX=0', '-DKCC_PHASE_' + phase + '=1', *files,
                        str(fix / 'host-daimos-path-v1.c'), '-o', str(work / name)],
                       cwd=source, check=True, timeout=300)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(build, (('cpp','CPP'), ('kparse','PARSE'),
                              ('kgen','GEN'), ('kopt','OPT'))))


def records(data):
    assert data[:7] == b'KPCODED' and int.from_bytes(data[7:12], 'big') >= 32
    pos = 37
    while pos < len(data):
        k = int.from_bytes(data[pos:pos+5], 'big')
        n = int.from_bytes(data[pos+5:pos+10], 'big')
        start = pos + 10
        pos = start + 5*n
        assert pos <= len(data)
        w = [int.from_bytes(data[i:i+5], 'big') for i in range(start,pos,5)]
        if k == 22 and w and w[0] in (38,39):
            yield start,w


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-frame-split-v66w.', dir=tmp) as path:
        work = Path(path)
        phases = Path(os.environ['KCC_PHASE_BIN']) if 'KCC_PHASE_BIN' in os.environ else work
        if phases == work:
            build_phases(work)
        baseline = os.environ.get('KCC_BASE_PHASE_BIN')
        count = rejected = 0
        seen = set()
        for fixture in FIXTURES:
            src = fixture.read_text()
            if fixture == FIXTURES[0]:
                src = src.replace('#include "../../codegen/kcc-ported/preserved-blt.c"',
                    (ROOT / 'tests/codegen/kcc-ported/preserved-blt.c').read_text())
            (work / 'probe.c').write_text(src)
            for cpu in ('pdp6','ka10','ki10','ks10'):
                for opt in ('-O','-n'):
                    flags = ['-Pgnu99', opt, '-x='+cpu, '-m=gas']
                    (work / 'probe.kpt').write_bytes(run([phases/'kcpp',*flags,'probe.c'],work))
                    run([phases/'kparse',*flags,'-S','probe.kpt','-o','probe.kir'],work)
                    run([phases/'kgen',*flags,'-S','probe.kir','-o','probe.kp'],work)
                    run([phases/'kopt','probe.kp','-o','probe.s'],work)
                    data = (work/'probe.kp').read_bytes()
                    recs = list(records(data))
                    for pos,w in recs:
                        if w[0] == 38:
                            assert len(w) == 3
                            seen.add('save')
                            mutations = ((1,0),(1,0o14),(2,0))
                        else:
                            assert len(w) == 5
                            seen.add('restore')
                            if w[4] & 4: seen.add('blt')
                            if w[4] & 2: seen.add('vla')
                            if w[4] & 1: seen.add('scratch')
                            mutations = ((1,0),(2,13),(3,0),(4,8))
                        # One record of each operation per CPU and mode.
                        key = (cpu,opt,w[0])
                        if key in seen: continue
                        seen.add(key)
                        for field,value in mutations:
                            offset = pos+5*field
                            (work/'bad.kp').write_bytes(data[:offset]+value.to_bytes(5,'big')+data[offset+5:])
                            run([phases/'kopt','bad.kp','-o','bad.s'],work,False)
                            rejected += 1
                    if baseline:
                        base = Path(baseline)
                        run([base/'kgen',*flags,'-S','probe.kir','-o','base.kp'],work)
                        run([base/'kopt','base.kp','-o','base.s'],work)
                    for asm in (('probe.s','base.s') if baseline else ('probe.s',)):
                        run([P10RUN,'--machine',cpu,'--mode','deposit','--start','1000',
                             '--exec-mode','step','--step-limit','100000000',
                             '--timeout','35','--workdir',work/('run'+str(count)),
                             '--name','frame','--expect','__test_exit=0',
                             ROOT/'support/crt0-upstream-v1.s',work/asm,
                             ROOT/'support/exit-v1.s',ROOT/'support/abort-v1.s'],work)
                        count += 1
                    print('PASS',fixture.name,cpu,opt,flush=True)
        assert {'save','restore','blt','vla'} <= seen, seen
        print(count,'guest executions;',rejected,'malformed records rejected',flush=True)


if __name__ == '__main__':
    main()
