#!/usr/bin/env python3
"""Execute only changed images identified by the v220 frame-repair scan."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,sha,require,L,guest=(V[k] for k in ('C','O','sha','require','L','guest'))
PARENT=M/'PDP6-GCC-FLOATING-REBIND-FINAL-20261206-V219.json'
MAIN=M/'PDP6-GCC-PACKED-PRICE-REGRESSION-20261206-V205A.json'


def load(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','scan','scan-work','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--existing-work',type=Path)
    p.add_argument('--das-snapshot',type=Path)
    p.add_argument('--jobs',type=int,default=4);a=p.parse_args();w=a.work;w.mkdir();prior=load(PARENT);scan=load(a.scan)
    require(scan['parent_sha256']==sha(PARENT),'scan parent')
    require(scan['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-frame-repair-v220.py'),'scan script')
    require(len(scan['natural_rows'])==924 and scan['natural_changed']==80,'scan domain')
    def source_check():
        drift={}
        allowed={'das/Makefile':'7d6c6937a46c3ae2feda12d8f5ab6fb29d36dcac85b903a060f39bab339dbeb8',
                 'das/das.c':'043d492349691aa5dd40bc3118bb1a990a97111250a1df5fb2790d84b28812da'}
        for n,h in scan['source_sha256'].items():
            current=sha(ROOT.parent/n)
            if current==h:continue
            require(a.das_snapshot is not None and current==allowed.get(n),'unreviewed source drift '+n)
            snap=a.das_snapshot/Path(n).name
            require(sha(snap)==h,'retained DAS snapshot '+n)
            drift[n]=dict(retained_sha256=h,current_sha256=current,snapshot=str(snap))
        return drift
    drift=source_check()
    require(scan['archive_sha256']==prior['archive_sha256'] and scan['tools_sha256']==prior['tools_sha256'],'toolchain identity')
    bin=a.prefix/'bin';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';require(sha(lib/'cc1')==scan['driver_selection']['cc1'],'cc1 drift')
    for n,h in scan['tools_sha256'].items():require(sha(bin/n)==h,'tool drift '+n)
    arcs={}
    for n,h in scan['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n);arcs[n]=O['archive'](lib/n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
    crt,abort=w/'crt.dobj',w/'abort.dobj'
    for obj,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):L['run']([bin/'das','-F','-C','-O',obj,src],obj.with_suffix('.log'),env)
    if a.existing_work:
        for f in (crt,abort):require(sha(f)==sha(a.existing_work/f.name),'existing startup identity')
    j205=load(M/'PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json');require(sha(MAIN)==j205['manifests'][MAIN.name],'main identity')
    oldrows={tuple(r[k] for k in ('bits','arch','opt','fixture')):r for r in load(MAIN)['rows']}
    changes=[r for r in scan['natural_rows'] if not r['identical']];require(len(changes)==80 and all(r['cell'].startswith('main-') for r in changes),'changed domain')
    def run(r):
        d=w/r['cell'];d.mkdir();src=a.scan_work/r['cell']/'oracle.c';asm=a.scan_work/r['cell']/'oracle.s';old=Path(r['origin']);key=tuple(r[k] for k in ('bits','arch','opt','fixture'));q=oldrows[key]
        require(sha(src)==q['input_sha256']==r['source_sha256'],'source identity');require(sha(asm)==r['assembly_sha256'] and sha(old/'oracle.s')==q['assembly_sha256']==r['old_assembly_sha256'],'assembly identity')
        for fn,k in (('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(old/fn)==q[k],'old artifact '+fn)
        obj=d/'oracle.dobj';L['run']([bin/'das','-F','-C','-O',obj,asm],d/'assemble.log',env)
        raw='raw72/' if r['bits']==72 else '';keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if r['arch']=='pdp6' else '')+raw+'libgcc.a')
        objs=[crt,obj,abort];L['run']([bin/'dlink','--integer-abi=%d'%r['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs,*[lib/n for n in keys]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:arcs[n] for n in keys},d,(),False)
        if a.existing_work:
            original=a.existing_work/r['cell']
            for f in ('oracle.dobj','guest.dxr','guest.map'):require(sha(d/f)==sha(original/f),'existing replay drift '+f)
            logs=guest(bin,original,addr,env,tuple(q['expected']),True)
        else:logs=guest(bin,d,addr,env,tuple(q['expected']),False)
        def size(p):
            v=O['words'](p);return [v[2]>>18,(v[1]>>18)-(v[2]>>18),v[1]&0o777777]
        before,after=size(old/'guest.dxr'),size(d/'guest.dxr')
        print('PASS',d.name,flush=True)
        return dict(**r,object_sha256=sha(obj),**link,**logs,old_size=before,new_size=after,size_delta=[b-a for a,b in zip(before,after)])
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(run,changes))
    require(source_check()==drift,'publication source drift')
    report=dict(schema='gcc-pdp6-frame-repair-replay-v220b',parent_sha256=sha(PARENT),scan_sha256=sha(a.scan),script_sha256=sha(Path(__file__)),cc1_sha256=scan['driver_selection']['cc1'],startup_sha256={'crt':sha(crt),'abort':sha(abort)},rows=rows,retained_source_drift=drift,existing_results_rechecked=bool(a.existing_work),guest_runs=2*len(rows),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'changed links;',2*len(rows),'guest results; TEXT delta',dict(Counter(r['size_delta'][0] for r in rows)),flush=True)


if __name__=='__main__':main()
