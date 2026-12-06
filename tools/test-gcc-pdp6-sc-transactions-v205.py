#!/usr/bin/env python3
"""Qualify existing SCmode storage semantics without changing the compiler.

Derive the SCmode case from the existing GNU-extension regression and
the v202 transaction fixture. The oracle uses known raw SF words.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-PACKED-ELEMENT-FINAL-20261206-V204C.json'
SC=ROOT/'tests/semantic/regression/gcc-packed-complex-words-v1.c'
BASE=ROOT/'tests/semantic/regression/gcc-pdp6-packed-transactions-v202.c'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-transactions-v202.py'))
C,O,sha,require,L,guest,observer,inspect=(V[k] for k in ('C','O','sha','require','L','guest','observer','inspect'))


def source():
    s=SC.read_text(encoding='ascii')
    t=BASE.read_text(encoding='ascii')
    head=s[s.index('typedef __complex__ float cf;'):s.index('static struct record records[4];')]
    edits=(
        ('__extension__ typedef unsigned long long wide;',head+'typedef cf wide;'),
        ('static volatile wide pair_value = 012345670123456701234ULL;',
         'static volatile float real_value = 1.00000001490116119384765625f;\n'
         'static volatile float imag_value = -1.00000001490116119384765625f;'),
        ('static void NI put_p(unsigned i,wide x) { watch_pair.r.a[i].x=x; }',
         'static wide NI put_p(unsigned i,wide x) { return watch_pair.r.a[i].x=x; }'),
        ('selector=i;s=scalar_value;p=pair_value;',
         'selector=i;s=scalar_value;__real__ p=real_value; __imag__ p=imag_value;'),
        ('bits.x=p;',
         'bits.x=p;\n        if(bits.w[0]!=0201400000001UL || bits.w[1]!=0576377777777UL)return 1;'),
        ('phase=3;put_p(selector,p);phase=0;',
         'phase=3;gotp=put_p(selector,p);phase=0;\n'
         '        if(__real__ gotp!=__real__ p || __imag__ gotp!=__imag__ p)return 1;'),
        ('if(gotp!=p)return 1;',
         'if(__real__ gotp!=__real__ p || __imag__ gotp!=__imag__ p)return 1;'),
    )
    for before,after in edits:
        require(t.count(before)==1,'fixture derivation anchor')
        t=t.replace(before,after)
    return t


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','startup-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    for n,h in prior['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'source drift '+n)
    for n,h in prior['manifests'].items():
        require(sha(M/n)==h,'parent report identity '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';bin=a.prefix/'bin'
    require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1 identity')
    for n,h in prior['tools_sha256'].items():
        require(sha(bin/n)==h,'tool drift '+n)
    for n,h in prior['archive_sha256'].items():
        require(sha(lib/n)==h,'archive drift '+n)
    a.work.mkdir()
    obs=a.work/'observer';obs.mkdir()
    exe,model=observer(obs)
    original=json.loads((M/'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json').read_text())
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):
        require(model[k]==original['observer'][k],'observer identity '+k)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','P10_AAP_INTERLEAVE_V1'):
        env.pop(n,None)
    crt,abort=a.work/'crt.dobj',a.work/'abort.dobj'
    for obj,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        L['run']([bin/'das','-F','-C','-O',obj,src],obj.with_suffix('.log'),env)
        require(sha(obj)==sha(a.startup_work/obj.name),'startup identity')
    def task(job):
        bits,arch,opt=job
        d=a.work/('%d-%s-%s'%job);d.mkdir()
        f=d/'oracle.c';f.write_text(source(),encoding='ascii')
        cmd=[bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,
             '-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',
             f,'-o',d/'oracle.s']
        L['run'](cmd,d/'compile.log',env)
        L['run']([bin/'das','-F','-C','-O',d/'oracle.dobj',d/'oracle.s'],d/'assemble.log',env)
        objs=[crt,d/'oracle.dobj',abort]
        raw='raw72/' if bits==72 else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                  '-M',d/'guest.map',*objs,*[lib/n for n in keys]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},d,(),False)
        logs=guest(bin,d,addr,env,(0,0),False)
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],
               WATCH202_M='%o'%addr['phase'])
        trace=d/'watch.log'
        L['run']([exe,d/'batch-v196.txt'],trace,e)
        text=trace.read_text()
        require('P10RUN_STOP_V1 HALT' in text and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[n]) in text
                for i,n in enumerate(('__test_exit','fail_id'))),'observer guest result')
        groups=inspect(trace,addr,False)
        # Negative control: an extra read of the aligned pair's first
        # word must be rejected even when all final values are correct.
        lines=text.splitlines(True)
        marker='WATCH202 %06o 0 1'%addr['phase']
        starts=0
        # Marker can be a combined R/W cycle; count all writing markers.
        for j,line in enumerate(lines):
            if line.startswith('WATCH202 %06o '%addr['phase']) and line.rstrip().endswith(' 1'):
                starts+=1
                if starts==13:
                    lines.insert(j+1,'WATCH202 %06o 1 0\n'%(addr['watch_pair']+4))
                    break
        require(starts==13,'negative control interval')
        negative=d/'watch-negative.log';negative.write_text(''.join(lines),encoding='ascii')
        try:inspect(negative,addr,False)
        except ValueError:pass
        else:raise ValueError('extra read accepted')
        print('PASS',d.name,flush=True)
        return dict(bits=bits,arch=arch,opt=opt,input_sha256=sha(f),
                    assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'oracle.dobj'),
                    trace_sha256=sha(trace),negative_trace_sha256=sha(negative),
                    groups=groups,**link,**logs)
    jobs=[(b,arch,opt) for b in (71,72) for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(task,jobs))
    for n,h in prior['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'publication drift '+n)
    report=dict(schema='gcc-pdp6-sc-transactions-v205',parent_sha256=sha(PARENT),
                cc1_sha256=sha(lib/'cc1'),script_sha256=sha(Path(__file__)),
                source_sha256={str(n.relative_to(ROOT.parent)):sha(n) for n in (SC,BASE)},
                observer=model,rows=rows,guest_runs=32,observer_runs=16,
                marked_intervals=256,sc_intervals=128,negative_trace_controls=16,
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 16 configurations, 32 guest executions, 128 SC intervals and 16 negative traces')


if __name__=='__main__':
    main()
