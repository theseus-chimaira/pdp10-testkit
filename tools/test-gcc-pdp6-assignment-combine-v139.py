#!/usr/bin/env python3
"""Replay indexed EXCH failures and verify guarded assignment combines."""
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
FIXTURE = REG / 'gcc-pdp6-assignment-combine-v139.c'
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
    prior = json.loads((ROOT / 'manifests/PDP6-GCC-MD-INVENTORY-20261204-V138.json').read_text())
    if sha(cc1(old)) != prior['cc1_sha256'] or sha(cc1(new)) == sha(cc1(old)):
        raise ValueError('wrong compiler pair')
    fixtures = [FIXTURE, REG / 'gcc-pdp6-blt-crossover-v59.c',
                REG / 'gcc-pdp6-aggregate-copy-v133.c',
                REG / 'gcc-pdp6-scalar-store-v138.c']

    def run(task):
        mode, fixture, bits, arch, opt, case = task
        prefix = old if mode == 'old' else new
        name = '%s-%s-%d-%s-%s-%d' % (mode, fixture.stem, bits, arch, opt, case)
        d = work / name
        d.mkdir()
        src = d / fixture.name
        src.write_bytes(fixture.read_bytes())
        asm = d / 'test-v139.s'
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
                    fn = ('changing_index','changing_volatile_index')[case-1]
                    if not re.search(r'\bexch\s+1,v?a\(1\)',body(asm.read_text(),fn)):
                        raise ValueError('old indexed EXCH not reproduced')
                if fixture == FIXTURE and mode == 'new' and opt in ('O2','Os'):
                    text = asm.read_text()
                    for fn in ('changing_index','changing_volatile_index'):
                        if re.search(r'\bexch\b',body(text,fn)):
                            raise ValueError('unsafe EXCH remains '+fn)
                    for fn, op in [('stable_index','exch'),('stable_address','exch'),
                                   ('clear_return','setzb'),('clear_volatile_return','setzb')]:
                        if not re.search(r'\b'+op+r'\b',body(text,fn)):
                            raise ValueError('compact assignment missing '+fn)
                    r['compact_controls'] = 4
                if fixture != FIXTURE:
                    # Compare old and new assembly for unaffected regressions.
                    before = d / 'before-v139.s'
                    subprocess.run([old/'bin/pdp10-dec-none-gcc',
                        '-I'+str(ROOT/'support/gcc'), '-I'+str(ROOT/'support/common'),
                        '-march='+arch, abi, '-'+opt, '-DCASE=0', '-S', src.name,
                        '-o', before],cwd=d,env=dict(os.environ,PDP10_PREFIX=str(old)),
                        stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                    r['before_assembly_sha256']=sha(before)
                    r['identical']=sha(before)==sha(asm)
                    r['blt_count']=len(re.findall(r'(?mi)^\s*blt\s',asm.read_text()))
                    if not r['identical']:
                        raise ValueError('unexpected adjacent fixture assembly delta')
                for emu in ('aap','simh'):
                    subprocess.run([prefix/'bin/p10run','--machine','pdp6',
                        '--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,
                        '--mode','deposit','--exec-mode','step','--step-limit','10000000',
                        '--timeout','30','--workdir',d/emu,'--name','assign-v139',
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

    tasks = [('old',FIXTURE,71,'pdp6','O2',c) for c in range(1,3)]
    tasks += list(itertools.product(('new',),(FIXTURE,),(71,72),('base','pdp6'),('O0','O1','O2','Os'),(0,)))
    tasks += list(itertools.product(('new',),fixtures[1:],(71,72),('base','pdp6'),('O2','Os'),(0,)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run,tasks))
    tools = lambda prefix: {n:sha(prefix/'bin'/n) for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')}
    evidence = dict(schema='gcc-pdp6-assignment-combine-v139',old_cc1_sha256=sha(cc1(old)),cc1_sha256=sha(cc1(new)),old_tools_sha256=tools(old),tools_sha256=tools(new),fixture_sha256={f.name:sha(f) for f in fixtures},test_sha256=sha(Path(__file__)),support_sha256={f.name:sha(f) for f in SUPPORT},results=results)
    with (work/'results-v139.json').open('x',encoding='ascii') as f:
        json.dump(evidence,f,indent=2,sort_keys=True)
        f.write('\n')
    print('%d/%d cells; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results)))
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
