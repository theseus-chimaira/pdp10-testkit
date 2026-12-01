#!/usr/bin/env python3
"""Exercise shared replay storage, streaming output and graph lifetimes."""
import os
from pathlib import Path
import tempfile
from importlib.util import spec_from_file_location, module_from_spec

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location('arith', ROOT/'tools/test-kcc-final-arithmetic-v67a.py')
arith = module_from_spec(spec)
spec.loader.exec_module(arith)
run = arith.run
PREFIX = arith.PREFIX


def words(data, start):
    while start < len(data):
        assert start + 10 <= len(data)
        kind = int.from_bytes(data[start:start+5], 'big')
        n = int.from_bytes(data[start+5:start+10], 'big')
        end = start+10+5*n
        assert end <= len(data)
        yield start, end, kind, [
            int.from_bytes(data[i:i+5], 'big')
            for i in range(start+10,end,5)]
        start = end


def record(kind, payload):
    return b''.join(v.to_bytes(5,'big') for v in [kind,len(payload),*payload])


def string_payload(s):
    return [len(s)] + [int.from_bytes(s[i:i+4].ljust(4,b'\0'),'big')
                       for i in range(0,len(s),4)]


def census(kir, kp):
    graphs = [w[1:4] for _,_,k,w in words(kir,9) if k == 1]
    peak = max(graphs, key=lambda g: 7*g[2])
    symbols = set()
    largest = 0
    switches = []
    for _,_,k,w in words(kp,37):
        if k == 2:
            symbols.add(w[0])
            largest = max(largest,len(symbols))
        elif k == 27:
            symbols.clear()
        elif k == 26:
            switches.append(w[4])
    print('graph types/symbols/nodes', peak, 'node words',peak[2]*7,
          'max KOPT symbols',largest,'switch sizes',switches,flush=True)
    return switches


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-consolidation-v67b.',dir=tmp) as path:
        root = Path(path)
        phase_dir = os.environ.get('KCC_PHASE_BIN')
        phases = Path(phase_dir) if phase_dir else root/'phases'
        if not phase_dir:
            phases.mkdir()
            spec = spec_from_file_location('frame',ROOT/'tools/test-kcc-frame-split-v66w.py')
            mod = module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.build_phases(phases)
        baseline = os.environ.get('KCC_BASE_PHASE_BIN')
        base = Path(baseline) if baseline else None
        fixtures = [ROOT/'tests/semantic/c99/c99-limit-switch-cases-v1.c',
                    ROOT/'misc/validation/kcc-kir-stream-v65b/fixture-v65b.c']
        identities = bad = executions = 0
        for fi,fixture in enumerate(fixtures):
            for cpu in ('pdp6','ka10','ki10','ks10'):
                for mode in ('-O','-n'):
                    work = root/(str(fi)+cpu+mode)
                    work.mkdir()
                    (work/'probe.c').write_bytes(fixture.read_bytes())
                    flags = ['-Pgnu99',mode,'-x='+cpu,'-m=gas']
                    (work/'probe.kpt').write_bytes(run([phases/'kcpp',*flags,'probe.c'],work))
                    run([phases/'kparse',*flags,'-S','probe.kpt','-o','probe.kir'],work)
                    run([phases/'kgen',*flags,'-S','probe.kir','-o','probe.kp'],work)
                    run([phases/'kopt','probe.kp','-o','probe.s'],work)
                    kp = (work/'probe.kp').read_bytes()
                    sw = census((work/'probe.kir').read_bytes(),kp)
                    if fi == 0:
                        assert 1023 in sw
                    if base:
                        run([base/'kgen',*flags,'-S','probe.kir','-o','base.kp'],work)
                        run([base/'kopt','base.kp','-o','base.s'],work)
                        assert (work/'probe.s').read_bytes() == (work/'base.s').read_bytes()
                        assert len(kp) <= (work/'base.kp').stat().st_size
                        identities += 1
                    # Keep the large-switch guest check on PDP-6; all
                    # CPUs/modes still compare the complete assembly.
                    if fi or cpu == 'pdp6':
                        run([PREFIX/'bin/p10run','--machine',cpu,'--mode','deposit',
                             '--start','1000','--exec-mode','step','--step-limit','100000000',
                             '--timeout','60','--workdir',work/'guest','--name','consolidation',
                             '--expect','__test_exit=0',ROOT/'support/crt0-upstream-v1.s',
                             work/'probe.s'],work)
                        executions += 1
                    if fi == 0:
                        start,end,_,w = next(r for r in words(kp,37) if r[2] == 26)
                        w[-1] = 0
                        (work/'bad.kp').write_bytes(kp[:start]+record(26,w)+kp[end:])
                        run([phases/'kopt','bad.kp','-o','bad.s'],work,False)
                        bad += 1
                    if fi == 1 and cpu == 'pdp6' and mode == '-O':
                        start = next(r[1] for r in words(kp,37) if r[2] == 1)
                        # Exercise the largest legal packed record, all
                        # tail alignments and legacy byte-string output.
                        valid = b''.join(record(19,string_payload(b';'+b'x'*n+b'\n'))
                                         for n in (0,1,2,3,8198))
                        valid += record(13,[5,9,*string_payload(b'A\0B\0C')])
                        (work/'strings.kp').write_bytes(kp[:start]+valid+kp[start:])
                        run([phases/'kopt','strings.kp','-o','strings.s'],work)
                        assert b';'+b'x'*8198+b'\n' in (work/'strings.s').read_bytes()
                        if base:
                            run([base/'kopt','strings.kp','-o','strings-base.s'],work)
                            assert (work/'strings.s').read_bytes() == (work/'strings-base.s').read_bytes()
                            identities += 1
                        for kind,payload in [(19,[5,0]),(19,[0,0]),
                                             (13,[5,0,*string_payload(b'ABCDE')]),
                                             (13,[4,9,*string_payload(b'ABCDE')])]:
                            (work/'bad.kp').write_bytes(kp[:start]+record(kind,payload)+kp[start:])
                            run([phases/'kopt','bad.kp','-o','bad.s'],work,False)
                            bad += 1
                    print('PASS',fixture.name,cpu,mode,flush=True)
        print(executions,'guest executions;',identities,'assembly identities;',
              bad,'malformed records rejected')


if __name__ == '__main__':
    main()
