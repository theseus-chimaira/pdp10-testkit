#!/usr/bin/env python3
"""Replay the exact natural output delta on both PDP-6 models."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
PARENT=M/'PDP6-GCC-REBIND-FINAL-20261207-V259.json'
ANCHOR='5bf62ffa4e28faa1a547c7a424350f92b35b972d166c77d684e18da90ea6df7d'
CC='05c90a3705e0bdbd63c1807b64fb9b0f06f4f0a4e0733fd4345a03333b971009'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','scan','scan-work','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT);scan=load(a.scan)
    require(scan['parent_sha256']==ANCHOR and scan['cc1_sha256']==CC
            and scan['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-narrow-natural-v260.py'),'scan')
    require(len(scan['rows'])==924 and scan['identical']==912 and scan['changed']==12,'natural extent')
    rows=[r for r in scan['rows'] if not r['identical']]
    require({r['cell'] for r in rows}=={'main-candidate-%d-%s-%s-gcc-packed-record-byte-position-v48d'%(b,arch,o)
                  for b in (71,72) for arch in ('base','pdp6') for o in ('O0','O2','Os')},'changed grid')
    bin=a.prefix/'bin';lib=a.prefix/V['LIB'].parent
    require(sha(lib/'cc1')==CC,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    base=load(M/'PDP6-GCC-IMAGE-FORMS-20261207-V259.json')
    require(sha(M/'PDP6-GCC-IMAGE-FORMS-20261207-V259.json')==p['manifests']['PDP6-GCC-IMAGE-FORMS-20261207-V259.json'],'old image report')
    old={r['cell']:r for r in base['natural']}
    oldprefix=Path(p['private_prefix'])
    crt,abort=w/'crt.dobj',w/'abort.dobj'
    for f,s in ((crt,ROOT/'support/crt0-upstream-v1.s'),(abort,ROOT/'support/abort-v1.s')):
        L['run']([bin/'das','-F','-C','-O',f,s],f.with_suffix('.log'),env)
    def task(r):
        name=r['cell'];_,_,bits,arch,opt,_=name.split('-',5);d=w/name;d.mkdir()
        src=a.scan_work/name/'oracle.c';asm=a.scan_work/name/'oracle.s'
        require(sha(src)==r['source_sha256'] and sha(asm)==r['assembly_sha256'],'source and assembly')
        original=oldprefix.parent/'natural-v258'/name/'oracle.s'
        require(sha(original)==r['old_assembly_sha256']==old[name]['assembly_sha256'],'old assembly')
        obj=d/'oracle.dobj';oldobj=d/'old.dobj'
        for f,s in ((obj,asm),(oldobj,original)):L['run']([bin/'das','-F','-C','-O',f,s],f.with_suffix('.log'),env)
        raw='raw72/' if bits=='72' else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        objs=[crt,obj,abort]
        L['run']([bin/'dlink','--integer-abi='+bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs,*[lib/n for n in keys]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},d,(),False)
        logs=guest(bin,d,addr,env,(0,0),False)
        before=O['object_data'](O['words'](oldobj));after=O['object_data'](O['words'](obj))
        sizes=lambda z:[len(z['text']),len(z['data']),z['bss']]
        print('PASS',name,sizes(before),sizes(after),flush=True)
        return dict(r,object_sha256=sha(obj),old_object_sha256=sha(oldobj),old_size=sizes(before),new_size=sizes(after),**link,**logs)
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(task,rows))
    report=dict(schema='gcc-pdp6-narrow-natural-replay-v260',parent_sha256=ANCHOR,
                cc1_sha256=CC,scan_sha256=sha(a.scan),script_sha256=sha(__file__),rows=done,
                startup_sha256={'crt':sha(crt),'abort':sha(abort)},guest_runs=24,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 12 changed objects / 24 guest outcomes')


if __name__=='__main__':main()
