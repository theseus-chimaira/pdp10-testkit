#!/usr/bin/env python3
"""Replay live narrow-store failures and verify guarded store lowering."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / 'tests/semantic/regression'
FIXTURE = REG / 'gcc-pdp6-scalar-store-v138.c'
SUPPORT = [ROOT / 'support' / name for name in
           ('crt0-upstream-v1.s', 'exit-v1.s', 'abort-v1.s')]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def body(asm, name):
    match = re.search(r'^' + name + r':\n(.*?)(?=\n\s*\n|\Z)', asm,
                      re.M | re.S)
    if not match:
        raise ValueError('missing function ' + name)
    return match.group(1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix', 'prefix', 'work'):
        p.add_argument('--' + arg, type=Path, required=True)
    a = p.parse_args()
    work = a.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    old, new = a.old_prefix.resolve(), a.prefix.resolve()
    cc1 = lambda prefix: prefix / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior = json.loads((ROOT / 'manifests/PDP6-GCC-MD-INVENTORY-20261204-V137.json').read_text())
    if sha(cc1(old)) != prior['cc1_sha256'] or sha(cc1(new)) == sha(cc1(old)):
        raise ValueError('wrong compiler pair')
    fixtures = [FIXTURE, REG / 'gcc-addressed-stack-parm-v60m.c',
                REG / 'gcc-narrow-register-truncation-v1.c',
                REG / 'gcc-scalar-extract-v60l.c']

    def run(task):
        mode, fixture, bits, arch, opt, case = task
        prefix = old if mode == 'old' else new
        name = '%s-%s-%d-%s-%s-%d' % (mode, fixture.stem, bits, arch, opt, case)
        d = work / name
        d.mkdir()
        src = d / fixture.name
        src.write_bytes(fixture.read_bytes())
        asm = d / 'test-v138.s'
        env = dict(os.environ, PDP10_PREFIX=str(prefix))
        abi = '-mlong-long-%dbit' % bits
        r = dict(name=name, fixture=fixture.name, status='FAIL', checks=[],
                 mode=mode, bits=bits, arch=arch, opt=opt, case=case)
        with (d / 'run.log').open('w') as log:
            try:
                subprocess.run([prefix / 'bin/pdp10-dec-none-gcc',
                    '-I'+str(ROOT/'support/gcc'), '-I'+str(ROOT/'support/common'),
                    '-march='+arch, abi, '-'+opt, '-DCASE=%d'%case,
                    '-da', '-S', src.name, '-o', asm], cwd=d, env=env,
                    stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
                dumps = list(d.glob('*.mach'))
                if len(dumps) != 1:
                    raise ValueError('missing final RTL dump')
                r.update(assembly_sha256=sha(asm), rtl_sha256=sha(dumps[0]))
                if fixture == FIXTURE and mode == 'old':
                    fn = ('q_live','h_live','vq_live','vh_live')[case-1]
                    insns = body(asm.read_text(), fn)
                    if not re.search(r'\b(?:movem|hrrm)\b', insns) or re.search(r'\b(?:andi|hrrzi)\b', insns):
                        raise ValueError('old bad output not reproduced')
                if fixture == FIXTURE and mode == 'new' and opt in ('O2','Os'):
                    text = asm.read_text()
                    for fn, extension in [('q_live','andi'),('h_live','hrrzi'),
                                          ('vq_live','andi'),('vh_live','hrrzi')]:
                        if not re.search(r'\b'+extension+r'\b',body(text,fn)):
                            raise ValueError('live extension missing '+fn)
                    for fn, store in [('q_dead','movem'),('h_dead','hrrm'),('h_word','hrrzm')]:
                        insns = body(text,fn)
                        if not re.search(r'\b'+store+r'\b',insns) or re.search(r'\b(?:andi|hrrzi)\b',insns):
                            raise ValueError('compact store missing '+fn)
                    r['compact_store_controls'] = 3
                for emu in ('aap','simh'):
                    subprocess.run([prefix/'bin/p10run','--machine','pdp6',
                        '--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,
                        '--mode','deposit','--exec-mode','step','--step-limit','10000000',
                        '--timeout','30','--workdir',d/emu,'--name','scalar-v138',
                        '--expect','__test_exit=%d'%(1 if mode=='old' else 0),
                        '--expect','fail_id=%d'%(case if mode=='old' else 0),
                        SUPPORT[0],asm,*SUPPORT[1:]],env=env,stdout=log,
                        stderr=subprocess.STDOUT,check=True,timeout=45)
                    r['checks'].append(emu)
                r['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:
                r['error']=str(exc)
        print(name,r['status'],r.get('error',''),flush=True)
        return r

    tasks = [('old',FIXTURE,71,'pdp6','O2',c) for c in range(1,5)]
    tasks += list(itertools.product(('new',),(FIXTURE,),(71,72),('base','pdp6'),('O0','O1','O2','Os'),(0,)))
    tasks += list(itertools.product(('new',),fixtures[1:],(71,72),('base','pdp6'),('O2','Os'),(0,)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run,tasks))
    tools = lambda prefix: {n:sha(prefix/'bin'/n) for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')}
    evidence = dict(schema='gcc-pdp6-scalar-store-v138',old_cc1_sha256=sha(cc1(old)),cc1_sha256=sha(cc1(new)),old_tools_sha256=tools(old),tools_sha256=tools(new),fixture_sha256={f.name:sha(f) for f in fixtures},test_sha256=sha(Path(__file__)),support_sha256={f.name:sha(f) for f in SUPPORT},results=results)
    with (work/'results-v138.json').open('x',encoding='ascii') as f:
        json.dump(evidence,f,indent=2,sort_keys=True)
        f.write('\n')
    print('%d/%d cells; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results)))
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
