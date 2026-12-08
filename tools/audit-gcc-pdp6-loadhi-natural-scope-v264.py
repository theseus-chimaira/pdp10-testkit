#!/usr/bin/env python3
"""Recompile only the retained natural cells with a loadhi emitter footprint.

The previous compiler remains the owner of all excluded evidence.
Select by actual old annotation and instruction text, and retain every
independent result despite failures. Re-execute changed assemblies only.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,O,L,guest=T['C'],T['O'],T['L'],T['guest']
M=ROOT/'manifests'
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(T['PARENT'])==T['ANCHOR'],'parent')
    p=load(T['PARENT']);cc=a.prefix/T['LIB'];lib=cc.parent
    require(sha(cc)==T['CC'],'candidate compiler')
    parent=M/'PDP6-GCC-LOADHI-BOUNDED-REVIEW-20261207-V263.json'
    require(sha(parent)=='8de5314f9be060ad7d1711dd98cc21ae1b040237b897ad15eb313e13df93759a','v263')
    partial=load(Path(load(parent)['private_work'])/'partial-v262.json')
    oldsrc=Path(partial['private_work'])/'before-v262-pdp10.c'
    newsrc=ROOT.parent/partial['changed_source']
    require(sha(oldsrc)==p['source_sha256'][partial['changed_source']] and sha(newsrc)==partial['candidate_source_sha256'],'source binding')
    before=oldsrc.read_text();after=newsrc.read_text()
    start=after.index('  /* A register-held pointer can be tested without clobbering any')
    end=after.index('  ops[0] = scratch;\n  /* A saved scratch word',start)
    require(before==after[:start]+after[end:],'single insertion in output helper')
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    require(sha(md)==p['source_sha256'][str(md.relative_to(ROOT.parent))],'unchanged MD')
    for n,h in p['generated'].items():require(sha(Path(partial['private_work'])/'build-r3-v262/gcc'/n)==h,'generated '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    af=M/'PDP6-GCC-ANNOTATED-REBIND-20261207-V261.json'
    nf=M/'PDP6-GCC-NARROW-NATURAL-20261207-V260.json'
    require(sha(af)==p['manifests'][af.name] and sha(nf)==p['manifest_sha256'][nf.name],'retained corpus')
    ann=load(af);nat=load(nf);prior={r['cell']:r for r in nat['rows']}
    require(len(prior)==len(ann['rows'])==924,'corpus extent')
    aw=Path(p['private_work'])/'annotated-v261';nw=Path(p['private_prefix']).parent/'natural-v260'
    selected=[];excluded=[];fingerprints=0
    for r in ann['rows']:
        name=r['cell'];f=aw/name/'oracle.s';q=prior[name];d=nw/name
        require(sha(f)==r['assembly_sha256'] and sha(d/'oracle.s')==r['plain_sha256']==q['assembly_sha256'] and sha(d/'oracle.c')==r['source_sha256']==q['source_sha256'],'old corpus '+name)
        text=f.read_text()
        hit=bool(re.search(r'\b(?:loadhi|zloadhi|sloadhi_1|sloadhi_2|storehi)\b|%LBP[NDP]',text))
        stream=bool(re.search(r'^\s*ldb [01],0\(017\)',text,re.M|re.I))
        require(not stream or hit,'missing footprint '+name)
        fingerprints+=stream
        (selected if hit else excluded).append(q)
    require(len(selected)==88 and len(excluded)==836 and fingerprints==80,'scope')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    bin=a.prefix/'bin';crt=w/'crt.dobj';abort=w/'abort.dobj'
    for f,s in ((crt,ROOT/'support/crt0-upstream-v1.s'),(abort,ROOT/'support/abort-v1.s')):
        L['run']([bin/'das','-F','-C','-O',f,s],f.with_suffix('.log'),env)
    def task(r):
        name=r['cell'];src=nw/name;d=w/name;d.mkdir()
        cmd=load(src/'command.json')
        require(sha(src/'command.json')==r['command_sha256'] and sha(Path(cmd[0]))==p['cc1_sha256'],'old compiler')
        cmd[0]=str(cc)
        (d/'oracle.c').write_bytes((src/'oracle.c').read_bytes());(d/'command.json').write_text(json.dumps(cmd)+'\n')
        with (d/'compile.log').open('xb') as f:subprocess.run(cmd,cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=90)
        h=sha(d/'oracle.s');row=dict(cell=name,source_sha256=sha(d/'oracle.c'),command_sha256=sha(d/'command.json'),old_assembly_sha256=r['assembly_sha256'],assembly_sha256=h,identical=h==r['assembly_sha256'])
        if row['identical']:return row
        _,_,bits,arch,opt,_=name.split('-',5)
        obj=d/'oracle.dobj';oldobj=d/'old.dobj'
        for f,s in ((obj,d/'oracle.s'),(oldobj,src/'oracle.s')):
            L['run']([bin/'das','-F','-C','-O',f,s],f.with_suffix('.log'),env)
        raw='raw72/' if bits=='72' else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        objs=[crt,obj,abort]
        L['run']([bin/'dlink','--integer-abi='+bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs,*[lib/n for n in keys]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},d,(),False)
        logs=guest(bin,d,addr,env,(0,0),False)
        sizes=lambda f:[len(z['text']),len(z['data']),z['bss']] if (z:=O['object_data'](O['words'](f))) else None
        row.update(object_sha256=sha(obj),old_object_sha256=sha(oldobj),old_size=sizes(oldobj),new_size=sizes(obj),**link,**logs)
        print('CHANGED PASS',name,row['old_size'],row['new_size'],flush=True)
        return row
    def collect(r):
        try:return task(r),None
        except Exception as e:return None,dict(cell=r['cell'],error=str(e))
    with ThreadPoolExecutor(max_workers=2) as ex:done=list(ex.map(collect,selected))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    report=dict(schema='gcc-pdp6-loadhi-natural-scope-v264',parent_sha256=T['ANCHOR'],cc1_sha256=T['CC'],script_sha256=sha(__file__),v263_sha256=sha(parent),old_annotation_sha256=sha(af),old_natural_sha256=sha(nf),source_sha256=sha(newsrc),selection='old loadhi-family annotation or BPN/BPD label; no stack LDB outside selection',selected_count=len(selected),excluded_count=len(excluded),excluded=[r['cell'] for r in excluded],rows=rows,errors=errors,changed=sum(not r['identical'] for r in rows),identical=sum(r['identical'] for r in rows),guest_runs=2*sum(not r['identical'] for r in rows),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(rows),'of',len(selected),'cells;',report['changed'],'changed;',len(errors),'errors')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
