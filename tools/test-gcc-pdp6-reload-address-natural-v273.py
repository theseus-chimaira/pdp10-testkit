#!/usr/bin/env python3
"""Run narrow conversions and packed-neighbor regression on both PDP-6 models."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess
import re

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
PARENT=ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V261.json'
ANCHOR='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--old',action='store_true')
    ap.add_argument('--fixture',type=Path,required=True)
    ap.add_argument('--previous-report',type=Path,action='append',default=[])
    a=ap.parse_args();w=a.work;w.mkdir();p=load(PARENT);FIXTURE=a.fixture.resolve()
    prior={}
    for f in a.previous_report:
        r=load(f);require(r['fixture_sha256']==sha(FIXTURE),'prior fixture')
        for q in r['rows']:
            if q['expected']==[0,0]:prior.setdefault(q['cell'],[]).append((f.with_suffix('')/q['cell'],q))
    require(sha(PARENT)==ANCHOR,'parent')
    bin=a.prefix/'bin';lib=a.prefix/V['LIB'].parent
    require(sha(lib/'cc1')=='c4ceb60739b7cb309d9d3d13362259c7927cacd1916be34300f594373e76c93b','compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==(lib/'cc1').resolve(),'driver identity')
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
        # Classify a wrong result only if both simulators completed
        # and agree on the reported failure. A compile/link error or
        # divergent simulator result is an independent cell error.
        reused=False;reuse_source=None
        try:
            for prevdir,q in prior.get(d.name,[]):
                if (q['assembly_sha256']==sha(d/'oracle.s')
                    and q['object_sha256']==sha(objs[1])
                    and sha(prevdir/'crt.dobj')==sha(objs[0])
                    and all(q[k]==v for k,v in link.items())):
                    oldlogs=guest(None,prevdir,addr,None,(0,0),True)
                    require(all(q[k]==v for k,v in oldlogs.items()),'prior guest logs')
                    for k in ('aap','simh'):(d/(k+'.log')).write_bytes((prevdir/(k+'.log')).read_bytes())
                    logs=guest(None,d,addr,None,(0,0),True)
                    reused=True;reuse_source=str(prevdir)
                    break
            if not reused:logs=guest(bin,d,addr,env,(0,0),False)
            want=(0,0)
        except ValueError:
            al=(d/'aap.log').read_text().splitlines()
            require(len(al)>=3 and 'P10RUN_STOP_V1 HALT' in al[0],'guest stop')
            want=tuple(int(l.split()[-1],8) for l in al[1:3])
            require(want[0]==1 and 1<=want[1]<=5000,'guest wrong-result status')
            logs=guest(bin,d,addr,env,want,True)
        text=(d/'annotated.s').read_text()
        names=re.findall(r'; \d+\t([^/\t]+)(?:/(\d+))?\t\[length = ',text)
        print('PASS',d.name,want,'retained' if reused else 'fresh',flush=True)
        return dict(cell=d.name,bits=bits,arch=arch,opt=opt,reused=reused,reuse_source=reuse_source,input_sha256=sha(src),
                    assembly_sha256=sha(d/'oracle.s'),annotated_sha256=sha(d/'annotated.s'),
                    object_sha256=sha(objs[1]),expected=list(want),annotations=names,**link,**logs)
    jobs=[(b,arch,opt) for b in (71,72) for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]
    # Keep every independent cell running even if a compile, link or
    # guest assertion fails. Report infrastructure errors separately.
    def collect(job):
        try:
            return task(job),None
        except Exception as exc:
            return None,dict(cell='%d-%s-%s'%job,error_type=type(exc).__name__,error=str(exc))
    with ThreadPoolExecutor(max_workers=4) as ex:outcomes=list(ex.map(collect,jobs))
    rows=[r for r,e in outcomes if r is not None]
    errors=[e for r,e in outcomes if e is not None]
    r=dict(schema='gcc-pdp6-reload-address-natural-v273',parent_sha256=ANCHOR,cc1_sha256=sha(lib/'cc1'),
           script_sha256=sha(__file__),fixture_sha256=sha(FIXTURE),old=a.old,rows=rows,guest_runs=2*len(rows),requested_cells=len(jobs),completed_cells=len(rows),errors=errors,
           wrong_result_cells=sum(x['expected']!=[0,0] for x in rows),source_complete=False,deployment_ready=False)

    with a.output.open('x',encoding='ascii') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(rows),'of',len(jobs),'cells;',len(errors),'errors;',r['wrong_result_cells'],'wrong-result cells')
    if errors or (not a.old and r['wrong_result_cells']):
        raise SystemExit(1)


if __name__=='__main__':main()
