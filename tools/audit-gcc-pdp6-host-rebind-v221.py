#!/usr/bin/env python3
"""Rebind the retained v220b natural/floating images to the V4 host DAS.

Verify exact objects and trace classes; independently replay linked images.
No new guest execution is implied by a successful identity comparison.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-emitted-price-v208.py'))
H=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-das-host-v218.py'))
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O,T,C,sha,require=V['O'],V['V'],V['C'],V['sha'],V['require']
PARENT=M/'PDP6-GCC-FRAME-REPAIR-FINAL-20261206-V220B.json'
SCAN=M/'PDP6-GCC-FRAME-REPAIR-SCAN-20261206-V220B.json'
REPLAY=M/'PDP6-GCC-FRAME-REPAIR-REPLAY-20261206-V220B.json'


def load(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','runtime-report','artifact-root','frame-work','das-snapshot','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=6);a=p.parse_args();w=a.work;w.mkdir();ar=a.artifact_root
    prior=load(PARENT);rr=load(a.runtime_report);scan=load(SCAN);replay=load(REPLAY)
    require(rr['parent_sha256']==sha(PARENT) and rr['script_sha256']==sha(ROOT/'tools/recheck-gcc-pdp6-runtime-v221.py'),'runtime report binding')
    for f in (SCAN,REPLAY):require(sha(f)==prior['manifests'][f.name],'parent manifest '+f.name)
    sources=dict(rr['source_sha256']);old_das=a.das_snapshot
    latest=old_das.parent/'das-v221a'
    require(sha(latest/'das.c')=='e85dbc3fec17563a6b23c4ac709abac269738db5ab2a4f05019a7d76e80515ca','reviewed native delta')
    require(sha(old_das/'das.c')==sources['das/das.c'],'old DAS source')
    for n,flags in (('das',[]),('das2',['-DDAS_PHASE2_PROGRAM'])):
        pre=[subprocess.check_output(['cc','-DDAS_HOST',*flags,'-E','-P','das.c'],cwd=d) for d in (old_das,latest)]
        require(pre[0]==pre[1] and sha(old_das/n)==sha(latest/n)==rr['tools_sha256'][n],'native-only host equality '+n)
    sources['das/das.c']=sha(latest/'das.c')
    def check():
        for n,h in sources.items():require(sha(ROOT.parent/n)==h,'source drift '+n)
        for n,h in rr['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool drift '+n)
        for n,h in rr['archive_sha256'].items():require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/n)==h,'archive drift '+n)
        require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')==rr['driver_selection']['cc1'],'cc1 drift')
    check()
    snapshot=a.das_snapshot;require(sha(snapshot/'das.c')==rr['source_sha256']['das/das.c'],'DAS source')
    require(sha(snapshot/'das_native_runtime.h')==rr['source_sha256']['das/das_native_runtime.h'],'DAS header')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('DAS_SCRATCH','GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
    trace_src=w/'trace-v221.c';trace_src.write_text(H['instrument']((snapshot/'das.c').read_text()),encoding='ascii');trace=w/'trace-v221'
    subprocess.run(['cc','-O2','-DDAS_HOST','-I'+str(snapshot),'-o',trace,trace_src],env=env,check=True)
    def assemble(src,out,flags,expected,trace_hash=None):
        with out.with_suffix('.log').open('wb') as log:subprocess.run([a.prefix/'bin/das',*flags,'-o',out,src],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(out)==expected,'host object drift '+str(src))
        with out.with_suffix('.trace').open('wb') as log:subprocess.run([trace,*flags,'-o',out,src],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(out)==expected,'trace object drift '+str(src))
        h=sha(out.with_suffix('.trace'))
        if trace_hash:require(h==trace_hash,'old trace drift '+str(src))
        obj=O['object_data'](O['words'](out));classes,rewrites=T['trace'](out.with_suffix('.trace'),obj['text']+obj['data'])
        require('I' not in classes[len(obj['text']):],'instruction in DATA')
        return obj,classes[:len(obj['text'])],dict(assembly_sha256=sha(src),object_sha256=expected,trace_sha256=h,rewrites=rewrites)
    # All runtime members, including those never extracted by a fixture.
    runtime=load(M/V['RUNTIME']);g4=load(M/'PDP6-GCC-RUNTIME-FINAL-20261205-V171A.json');build=M/'PDP6-GCC-RUNTIME-BUILD-20261205-V164.json'
    require(sha(M/V['RUNTIME'])==g4['evidence_sha256']['words'] and sha(build)==g4['evidence_sha256']['build'],'runtime provenance binding')
    rt={(r['archive'],r['offset']):r for r in runtime['rows']};builddir=ar/'gcc-task-g4-runtime-v164.eYyFQiu5/rebuild-r2-v164';jobs=[]
    for arc,r in sorted(load(build)['archives'].items()):
        for m in r['members']:
            raw=arc.startswith('raw72/');key=Path(m['member']);q=rt[arc,m['offset']]
            src=builddir/'libgcc-members'/key.parent/key.stem/'member.s' if 'recipe' in m else builddir/('native' if not raw or m['member'] in T['T']['CORE'] else 'raw')/(m['member']+'.s')
            require(sha(src)==q['assembly_sha256']==m['assembly_sha256'] and q['object_sha256']==m['object_sha256'],'runtime member identity')
            jobs.append((arc,m['offset'],src,['-B',*m['assembler_flags']],q))
    require(len(jobs)==263,'runtime domain');d=w/'runtime';d.mkdir()
    def rtjob(item):
        i,(arc,offset,src,flags,q)=item;o,k,r=assemble(src,d/('%03d.dobj'%i),flags,q['object_sha256'],q['trace_sha256']);return (arc,offset),(o,k,dict(archive=arc,offset=offset,**r))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rtdata=dict(ex.map(rtjob,enumerate(jobs)))
    print('PASS 263 runtime objects and traces',flush=True)
    # Historical G3 fixture objects are not all accepted by -B; preserve
    # their original assembler mode, including negative policy distinctions.
    g3=load(M/H['G3'].name);fixture=load(M/'PDP6-GCC-DLINK-LH18-REPLAY-20261205-V149.json')['fixtures'];d=w/'g3';d.mkdir()
    def g3job(r):
        n=r['fixture'];q=fixture[n];src=ar/'gcc-task-g3-reloc-v149.xMuYerb0/lh-replay-r3-v149'/(n+'.s');require(sha(src)==q['source_sha256'] and q['object_sha256']==r['sha256'],'G3 identity');out=d/(n+'.dobj');subprocess.run([a.prefix/'bin/das','-C','-o',out,src],env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60);require(sha(out)==r['sha256'],'G3 object drift '+n);return dict(fixture=n,object_sha256=sha(out))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:g3rows=list(ex.map(g3job,g3['fixture_objects']))
    require(len(g3rows)==201,'G3 domain');print('PASS 201 G3 fixture objects',flush=True)
    # Natural corpus: exact previous images for unchanged assembly; use
    # v220b artifacts for the 80 changed cells. Dedup identical asm/object.
    old208=load(M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json');ledger=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz';require(sha(ledger)==old208['manifests'][ledger.name],'v208 ledger');raw=gzip.decompress(ledger.read_bytes());require(hashlib.sha256(raw).hexdigest()==old208['emitted_uncompressed_sha256'],'ledger raw');oldledger=json.loads(raw);del raw
    refs={(r['assembly_sha256'],r['object_sha256']):r['trace_sha256'] for r in oldledger['traced_objects']};del oldledger
    changed={r['cell']:r for r in replay['rows']};require(len(changed)==80,'changed cells')
    cells=[];distinct={};d=w/'natural';d.mkdir()
    for r in scan['natural_rows']:
        name=r['cell'];origin=Path(r['origin']);src=a.frame_work/'natural-scan-r3-v220b'/name/'oracle.s';require(sha(src)==r['assembly_sha256'],'natural assembly identity')
        art=origin if r['identical'] else a.frame_work/'changed-v220b'/name
        obj=art/'oracle.dobj';key=(sha(src),sha(obj));require(r['identical']==(name not in changed),'change membership')
        if r['identical']:require(key in refs,'retained shape')
        else:require(key[1]==changed[name]['object_sha256'],'changed object identity')
        distinct.setdefault(key,src);cells.append((r,art,key))
    require(len(cells)==924,'natural domain')
    for n in ('crt0-upstream-v1.s','abort-v1.s'):
        src=ROOT/'support'/n;matches=[k for k in refs if k[0]==sha(src)];require(len(matches)==1,'startup');distinct[matches[0]]=src
    def naturaljob(item):
        i,(key,src)=item;return key,assemble(src,d/('%04d.dobj'%i),['-B','-F','-C'],key[1],refs.get(key))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:nd=dict(ex.map(naturaljob,enumerate(distinct.items())))
    startup=[next(nd[k] for k in nd if k[0]==sha(ROOT/'support'/n)) for n in ('crt0-upstream-v1.s','abort-v1.s')]
    arcs={n:O['archive'](a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/n) for n in rr['archive_sha256']};D=C['T']['D']
    def linked(roots,arc,art,known=None):
        objs,selected,defs=O['resolve']([x[0] for x in roots],{n:arcs[n] for n in arc});tw,dw,bw,addr,image=O['replay_image'](objs,defs,0o1000)
        want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
        require(list(O['words'](art/'guest.dxr'))==want,'image replay '+str(art));require(addr=={s:int(v,8) for s,v in (l.split() for l in (art/'guest.map').read_text().splitlines())},'map replay');require(O['replay_entry'](objs,addr,0o1000,tw+dw)==0o1000,'entry')
        if known:require(sha(art/'guest.dxr')==known['image_sha256'] and sha(art/'guest.map')==known['map_sha256'],'guest identity')
        kinds=[x[1] for x in roots]+[rtdata[k][1] for k in selected];pos=0;forms=Counter()
        for obj,k in zip(objs,kinds):
            forms.update(F['form_counts'](obj,k,image[pos:pos+len(k)],True));pos+=len(k)
        require(pos==tw,'TEXT extent');return dict(selected=[list(x) for x in selected],image_sha256=sha(art/'guest.dxr'),map_sha256=sha(art/'guest.map'),forms=F['pairs'](forms))
    def linkjob(item):
        r,art,key=item;raw='raw72/' if r['bits']==72 else '';arc=[raw+'freestanding/libp10c-v2.a',('pdp6/' if r['arch']=='pdp6' else '')+raw+'libgcc.a'];return dict(cell=r['cell'],object_sha256=key[1],**linked([startup[0],nd[key],startup[1]],arc,art,changed.get(r['cell'])))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:natural=list(ex.map(linkjob,cells))
    print('PASS',len(nd),'distinct natural objects;',len(natural),'image/map replays',flush=True)
    # Floating roots in the actual p10run -c mode; reuse v220b fresh
    # reports and retained F77 evidence (which retains old SIMH identity).
    f219=load(M/'PDP6-GCC-FLOATING-REBIND-20261206-V219.json');foldrefs={r['cell']:r for r in f219['rows'] if r['group']=='fold'};comprefs={(r['cell'],r['backend']):r for r in scan['composed']['220b']['guests']}
    comp=Path((a.frame_work/'composed-v220b.log').read_text().splitlines()[0].split('Evidence: ')[1]);fold=ar/'gcc-pdp6-fold-exec-v77.8ypu37me';d=w/'floating';d.mkdir();jobs=[]
    for n,r in sorted(foldrefs.items()):jobs.append(('fold',n,r['arch'],r['bits'],fold/n,ROOT/'support/crt0-upstream-v1.s',r))
    for cell in sorted(comp.glob('current-*')):
        if cell.is_dir():
            _,arch,bits,opt,kind=cell.name.split('-');jobs.append(('composed',cell.name,arch,int(bits),cell,comp/'crt-v115.s',None))
    require(len(jobs)==126,'floating cells')
    def fpjob(item):
        i,(group,name,arch,bits,cell,crt,old)=item;dest=d/('%03d'%i);dest.mkdir();roots=[]
        refs2=sorted((cell/'aap').glob('p10run-*.dobj'))
        for j,ref in enumerate(refs2):
            stem=ref.name.split('-',2)[2][:-5];src=crt if j==0 else cell/(stem+'.s');require(src.stem==stem,'root order')
            tr=None
            if old:
                q=old['roots'][j];require(sha(ref)==q['object_sha256'],'F77 DOBJ');tr=q['trace_sha256']
            roots.append(assemble(src,dest/('%02d.dobj'%j),['-c'],sha(ref),tr))
        arc=[('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'];out=linked(roots,arc,cell/'aap',old['reports']['aap'] if old else comprefs[name,'aap'])
        for backend in ('aap','simh'):
            known=old['reports'][backend] if old else comprefs[name,backend];r=cell/backend/'guest.report.txt';require(sha(r)==known['report_sha256'] and 'result=PASS\n' in r.read_text(),'floating guest identity');require(sha(r.parent/'guest.dxr')==known['image_sha256']==out['image_sha256'] and sha(r.parent/'guest.map')==known['map_sha256']==out['map_sha256'],'paired image')
        return dict(group=group,cell=name,roots=[x[2] for x in roots],**out)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:fp=list(ex.map(fpjob,enumerate(jobs)))
    require(sum(len(r['roots']) for r in fp)==426,'floating roots');print('PASS 426 floating roots; 126 paired images',flush=True)
    # Consolidate normalized forms from actual linked images and all
    # runtime members. No timing promotion: compare to the old ledger.
    forms=Counter()
    for r in natural+fp:forms.update({tuple(f):n for f,n in r['forms']})
    for obj,k,r in rtdata.values():forms.update(F['form_counts'](obj,k,obj['text'],False))
    check();report=dict(schema='gcc-pdp6-host-rebind-v221',parent_sha256=sha(PARENT),runtime_report_sha256=sha(a.runtime_report),script_sha256=sha(Path(__file__)),trace_source_sha256=sha(trace_src),trace_binary_sha256=sha(trace),source_sha256=sources,retained_das_source_sha256=rr['source_sha256']['das/das.c'],native_only_host_equivalence=True,tools_sha256=rr['tools_sha256'],runtime_rows=[v[2] for v in rtdata.values()],g3_rows=g3rows,natural_objects=[v[2] for v in nd.values()],natural_rows=natural,floating_rows=fp,forms=F['pairs'](forms),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS current linked/runtime forms',len(forms),flush=True)


if __name__=='__main__':main()
