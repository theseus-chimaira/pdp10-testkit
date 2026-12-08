#!/usr/bin/env python3
"""Check independent volatile C accesses through the real compiler."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess
import re

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-memory-v256.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
FIXTURE=ROOT/'tests/semantic/regression/gcc-pdp6-boolean-volatile-v256.c'


def inspect(text,addr):
    groups=[];current=None
    for line in text.splitlines():
        if not line.startswith('WATCH202 '):continue
        _,a,r,w=line.split();a=int(a,8);r=int(r);w=int(w)
        if a==addr['phase']:
            require(w==1,'marker write')
            if current is None:current=[]
            else:groups.append(current);current=None
        elif current is not None:
            require(a==addr['watch_scalar']+3,'unexpected object access')
            current.append([r,w])
    require(current is None and len(groups)==14,'interval domain')
    rw=[[[1,1]],[[1,0],[0,1]]]
    for i,g in enumerate(groups[:11]):require(g in rw,'RMW access '+str((i,g)))
    # A single store may use the machine's combined core cycle (SETCAB).
    # No separate load request is permitted for the pure store.
    require(groups[11] in ([[0,1]],[[1,1]]),'store access')
    require(groups[12] in [x+[[1,0]] for x in rw],'distinct reread')
    require(groups[13]==[[1,0],[1,0]],'two volatile reads')
    return groups


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(ROOT/'manifests/PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json')
    require(sha(ROOT/'manifests/PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json')=='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3','parent')
    bin=a.prefix/'bin';lib=a.prefix/V['LIB'].parent
    require(sha(lib/'cc1')==p['cc1_sha256'],'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==(lib/'cc1').resolve(),'driver identity')
    ob=w/'observer';ob.mkdir();exe,model=V['OBS']['observer'](ob)
    orig=load(ROOT/'manifests/PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json')['observer']
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):require(model[k]==orig[k],'observer identity '+k)
    def task(job):
        bits,arch,opt=job;d=w/('%d-%s-%s'%job);d.mkdir()
        src=d/'oracle.c';src.write_bytes(FIXTURE.read_bytes())
        cmd=[bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',src,'-o',d/'oracle.s']
        L['run'](cmd,d/'compile.log',env)
        L['run'](cmd[:-1]+[d/'annotated.s','-dp'],d/'annotate.log',env)
        objs=[d/'crt.dobj',d/'oracle.dobj']
        for f,s in zip(objs,(ROOT/'support/crt0-upstream-v1.s',d/'oracle.s')):
            L['run']([bin/'das','-F','-C','-O',f,s],f.with_suffix('.log'),env)
        raw='raw72/' if bits==72 else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        L['run']([bin/'dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs,*[lib/k for k in keys]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},d,(),False)
        logs=guest(bin,d,addr,env,(0,0),False)
        L['run']([exe,d/'batch-v196.txt'],d/'watch.log',dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],WATCH202_M='%o'%addr['phase']))
        trace=(d/'watch.log').read_text();groups=inspect(trace,addr)
        # Delete one of the final independent reads; it must fail despite
        # the same final RAM values. Preserve the actual negative trace.
        lines=trace.splitlines(True);mark='WATCH202 %06o '%addr['phase'];target='WATCH202 %06o 1 0'% (addr['watch_scalar']+3)
        seen=0;deleted=False
        for i,l in enumerate(lines):
            if l.startswith(mark):seen+=1
            if seen==27 and l.strip()==target:
                del lines[i];deleted=True;break
        require(deleted,'missing negative control')
        neg=''.join(lines);(d/'watch-negative.log').write_text(neg)
        try:inspect(neg,addr)
        except ValueError:pass
        else:raise ValueError('lost volatile read accepted')
        text=(d/'annotated.s').read_text()
        names=re.findall(r'; \d+\t([^/\t]+)(?:/(\d+))?\t\[length = ',text)
        print('PASS',d.name,groups,flush=True)
        return dict(cell=d.name,bits=bits,arch=arch,opt=opt,input_sha256=sha(src),assembly_sha256=sha(d/'oracle.s'),annotated_sha256=sha(d/'annotated.s'),object_sha256=sha(objs[1]),watch_sha256=sha(d/'watch.log'),negative_sha256=sha(d/'watch-negative.log'),groups=groups,annotations=names,**link,**logs)
    jobs=[(b,arch,opt) for b in (71,72) for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]
    with ThreadPoolExecutor(max_workers=2) as ex:rows=list(ex.map(task,jobs))
    r=dict(schema='gcc-pdp6-boolean-producer-v259',parent_sha256='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3',cc1_sha256=sha(lib/'cc1'),script_sha256=sha(__file__),fixture_sha256=sha(FIXTURE),observer=model,rows=rows,guest_runs=32,observer_runs=16,marked_intervals=224,negative_controls=16,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 16 C configurations, 224 volatile intervals and 16 lost-read controls')


if __name__=='__main__':main()
