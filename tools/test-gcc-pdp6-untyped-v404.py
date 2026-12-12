#!/usr/bin/env python3
"""Exercise GNU untyped call with register and stack arguments, on both models.

An observed mismatch is recorded separately from a build/emulator error.
--expect-baseline is a negative control for the installed v382 compiler;
without it, both fixtures must pass.
"""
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
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix', type=Path, default=Path(os.environ['PDP10_PREFIX']))
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--observer', type=Path)
    p.add_argument('--expect-baseline', action='store_true')
    a = p.parse_args()
    prefix, work = a.prefix.resolve(), a.work.resolve()
    work.mkdir()
    gcc = prefix/'bin/pdp10-dec-none-gcc'
    runner = prefix/'bin/p10run'
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6',
                'DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1'):
        env.pop(key, None)
    cc1 = Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()
    cc_hash = sha(cc1)
    if a.expect_baseline and cc_hash != '493a3f0bdc3204467e1d594b302378c05093097e729749a7f9d3e57e5c95e468':
        raise ValueError('wrong baseline compiler')
    obs = [gcc,'-B'+str(a.observer.resolve())+'/'] if a.observer else None
    if obs and Path(subprocess.check_output([*obs,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve() != a.observer.resolve()/'cc1':
        raise ValueError('wrong observer')
    fixtures = {
        'aggregate': ROOT/'tests/semantic/regression/gcc-pdp6-untyped-aggregate-v404.c',
        'extra': ROOT/'tests/semantic/regression/gcc-pdp6-untyped-extra-v402.c',
        'stack-save': ROOT/'tests/semantic/regression/gcc-pdp6-stack-save-v402.c',
        'legacy': ROOT/'tests/semantic/regression/gcc-pdp6-untyped-varargs-v402.c',
    }
    support = [ROOT/'support'/s for s in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(j):
        kind,bits,arch,opt = j
        cell = '%s-%s-%s-%s'%j
        d = work/cell
        d.mkdir()
        row = dict(cell=cell,kind=kind,status='ERROR',models={})
        flags = ['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=gnu99','-ffreestanding']
        def command(cmd, log):
            proc = subprocess.run(cmd,cwd=d,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
            (d/log).write_text(proc.stdout)
            return proc
        try:
            src = d/'oracle.c'
            src.write_bytes(fixtures[kind].read_bytes())
            cmd = flags+['-S',src,'-o','oracle.s']
            if command([gcc,*cmd],'compile.log').returncode:
                raise ValueError('compile failure')
            row['assembly_sha256'] = sha(d/'oracle.s')
            if obs:
                (d/'oracle.s').rename(d/'plain.s')
                if command([*obs,*cmd],'trace.log').returncode:
                    raise ValueError('observer compile failure')
                if sha(d/'oracle.s') != row['assembly_sha256']:
                    raise ValueError('observer changed assembly')
                row['nonnull_577'] = len(re.findall(r'^LOWER370 577 1$',(d/'trace.log').read_text(),re.M))
                if kind!='stack-save' and not row['nonnull_577']:
                    raise ValueError('untyped_call not observed')
            for model in ('aap','simh'):
                dest = d/model
                cmd = [runner,'--machine','pdp6','--emulator',model,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',dest,'--name','untyped-v404','--expect','__test_exit=0','--expect','fail_id=0']
                for flag in flags[:3]:
                    cmd += ['--gcc-extra',flag]
                proc = command([*cmd,support[0],d/'oracle.s',*support[1:]],model+'.log')
                report = dest/'untyped-v404.report.txt'
                text = report.read_text()
                status = 'PASS' if proc.returncode == 0 and 'result=PASS' in text else 'ERROR'
                if ('termination=HALT' in text or 'HALT instruction, PC: 000000' in text) and 'result=FAIL' in text and 'rc=0' in text and 'FAIL: fail_id: got ' in proc.stdout:
                    status = 'WRONG_RESULT'
                row['models'][model] = dict(status=status,diagnostic=proc.stdout,report_sha256=sha(report),log_sha256=sha(d/(model+'.log')),image_sha256=sha(dest/'untyped-v404.dxr'))
            statuses = {m['status'] for m in row['models'].values()}
            if len(statuses)==1:
                row['status'] = statuses.pop()
        except Exception as e:
            row['error'] = str(e)
        return row
    jobs = list(itertools.product(fixtures,(71,72),('base','pdp6'),('O0','O1','O2','Os')))
    rows = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(run,jobs):
            rows.append(row)
            print(row['cell'],row['status'],row.get('error',''),flush=True)
    if sha(cc1)!=cc_hash:
        raise ValueError('compiler changed during test')
    result = dict(schema='gcc-pdp6-untyped-v404',compiler_sha256=cc_hash,
                  script_sha256=sha(__file__),fixture_sha256={k:sha(v) for k,v in fixtures.items()},
                  support_sha256={str(s):sha(s) for s in support},rows=rows)
    with a.output.open('x') as out:
        json.dump(result,out,indent=2,sort_keys=True)
        out.write('\n')
    # Baseline must reproduce a stack wrong result, not a harness error.
    if a.expect_baseline:
        assert all(r['status'] in ('PASS','WRONG_RESULT') for r in rows)
        assert any(r['kind']=='stack' and r['status']=='WRONG_RESULT' for r in rows)
    else:
        assert all(r['status']=='PASS' for r in rows)

if __name__ == '__main__':
    main()
