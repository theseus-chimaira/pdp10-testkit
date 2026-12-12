#!/usr/bin/env python3
"""Rebind clean v361 compiler to selected v359, lowerings and FP sources.

Compare actual output before assigning any retained evidence. Lowering
images with changed assembly or objects are independently replayed and
executed in the original harness; FP differences are explicit blockers
for separate full-image replay. Never change the classification.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-pointer-selection-v359.py'))
require,run,B,LIB=(V[k] for k in ('require','run','B','LIB'))
F=V['V'];O,C=F['O'],F['C']
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ANCHORS={
 'PDP6-GCC-PHASE-G-POINTER-SELECTION-20261208-V360.json':'0cf0c1b69599c60e23374669164f2f36763bb1fa445722f3c1062ad0eeb4f950',
 'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json':'49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5',
 'PDP6-GCC-PRODUCER-FLOATING-RUNTIME-REBIND-20261207-V307.json':'389b561518d15298077a2a04bd81bb677c8d91a29f429d97727179423cc0dc8b',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
 'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json':'651eee63167c01659740ec5328489636f93009b8fa61e3aa3af88277f184f032',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    sel,lower,fp,nat,fp226=[load(M/n,h) for n,h in ANCHORS.items()];cw=cand.parent;require((cw/'stage').read_text().strip()=='COMPLETE','clean build');cc=sha(cand/LIB/'cc1');require(sha(cw/'build-v361/gcc/cc1')==cc,'clean binary');require(sha(cw/'source-v361/gcc/config/pdp10/pdp10.c')==sel['candidate_source_sha256'],'source')
    generated={};base=Path.home()/'tmp/gcc-phase-g-clean-v354-r3.jcIErC48';v355=load(M/'PDP6-GCC-PHASE-G-CLEAN-DELTA-20261208-V355.json',F['DELTA'])
    for n,h in v355['generated_sha256'].items():require(sha(cw/'build-v361/gcc'/n)==h,'generated '+n);generated[n]=h
    for n,h in v355['libgcc_sha256'].items():require(sha(cw/'build-v361/gcc'/n)==h,'libgcc '+n)
    def bind():
        for k,h in sel['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(cc if k.endswith('/cc1') else h),'install '+k)
        for k,h in sel['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    gcc=cand/'bin/pdp10-dec-none-gcc';require(Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(cand/LIB/'cc1').resolve(),'driver')
    prior=load(Path(sel['work'])/'selection.json',sel['reports']['selection.json']);meta={x['cell']:x for x in load(Path(nat['work'])/'linked.json',nat['reports']['linked.json'])['rows']};require(len(meta)==len(prior['rows'])==924,'natural extent')
    support=load(base/'natural-delta.json',v355['reports']['natural-delta.json'])['support_sha256'];require(all(sha(k)==h for k,h in support.items()),'support identity')
    fpgrid=load(M/'PDP6-GCC-FLOATING-GRID-20261206-V226.json',fp226['manifests']['PDP6-GCC-FLOATING-GRID-20261206-V226.json']);fp306=load(Path(fp['private_work'])/'floating-r2-v306.json',fp['reports']['floating-r2-v306.json']);fprows={(r['group'],r['cell']):r for r in fp306['rows']};require(len(fprows)==126 and sum(len(r['compiled']) for r in fpgrid['rows'])==300,'FP extent')
    lowerrows=lower['lowering']['rows'];require(len(lowerrows)==130,'lowering extent');lw=Path(lower['work'])/'lowering'
    # Check historical source-generators and support identities from v334.
    L=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-lowering-v334.py'))
    for key,h in L['ANCHORS'].items():
        q=load(M/('PDP6-GCC-'+key+'.json'),h)
        for k,v in q.get('support_sha256',{}).items():require(sha(ROOT/k if k.startswith('support/') else ROOT/'support'/k)==v,'lowering support '+k)
    arcs={k.removeprefix(str(LIB)+'/'):O['archive'](prefix/k) for k in sel['installed_sha256'] if k.startswith(str(LIB)+'/') and k.endswith('.a')}
    comp=Path((Path.home()/'tmp/gcc-frame-v220.5RpypukQ/composed-v220b.log').read_text().splitlines()[0].split('Evidence: ')[1]);folds=sorted(Path.home().glob('tmp/gcc-pdp6-fold-exec-v77.*'))
    def flags(bits,arch,opt):return ['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt]
    def libraries(bits,arch):
        raw='raw72/' if bits==72 else '';return [raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a']
    def natural(x):
        n=x['cell'];z=meta[n];d=w/'natural'/n;d.mkdir(parents=True);src=Path(sel['work'])/'audit'/n/'oracle.c';require(sha(src)==x['source_sha256'],'source');(d/'oracle.c').write_bytes(src.read_bytes());args=flags(z['bits'],z['arch'],z['opt'])+['-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s'];run([gcc,*args],d/'compile.log',d,env);run([cand/'bin/das','-B','-F','-C','-o','oracle.dobj','oracle.s'],d/'assemble.log',d,env);ah,oh=sha(d/'oracle.s'),sha(d/'oracle.dobj');require(ah==x['assembly_sha256'] and oh==x['object_sha256'],'clean natural mismatch '+n);return dict(domain='natural',cell=n,status='IDENTICAL',source_sha256=sha(src),assembly_sha256=ah,object_sha256=oh)
    def floating(r):
        n=r['cell'];d=w/'floating'/r['group']/n;d.mkdir(parents=True);old={x['name']:x for x in fprows[r['group'],n]['compiled']};args=flags(r['bits'],r['arch'],r['opt'])+(['-std=gnu99'] if r['group']=='fold' else ['-std=c99','-mtune=pdp6']);results=[]
        for x in r['compiled']:
            if r['group']=='fold':candidates=[(f/n).parent/x['name'] for f in folds];src=next(f for f in candidates if f.is_file() and sha(f)==x['source_sha256'])
            else:src=comp/('%d-%s-sources'%(r['bits'],n.split('-')[-1]))/x['name']
            require(sha(src)==x['source_sha256']==old[x['name']]['source_sha256'],'FP source');out=d/(src.stem+'.s');run([gcc,*args,'-S',src,'-o',out],out.with_suffix('.log'),d,env);ah=sha(out);require(sha(Path(fp['private_work'])/'floating-r2-v306'/r['group']/n/out.name)==old[x['name']]['assembly_sha256'],'historical FP assembly');results.append(dict(name=x['name'],source=str(src),source_sha256=sha(src),assembly_sha256=ah,identical=ah==x['assembly_sha256']==old[x['name']]['assembly_sha256']))
        return dict(domain='floating',cell=r['group']+'/'+n,status='IDENTICAL' if all(x['identical'] for x in results) else 'CHANGED',compiled=results)
    def lowering(r):
        group,n=r['group'],r['cell'];old=lw/group/n;d=w/'lowering'/group/n;d.mkdir(parents=True);srcs=list(old.glob('*.c'));require(len(srcs)==1,'lowering source');src=srcs[0];require(sha(src)==r['source_sha256'] and sha(old/'caller-v334.s')==r['assembly_sha256'],'lowering baseline');(d/src.name).write_bytes(src.read_bytes());arch,opt=n.split('-')[-2:];bits=next((int(x) for x in n.split('-') if x in ('71','72')),71);args=flags(bits,arch,opt)+['-da','-dP','-S'];args+=['-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common')] if group in ('movement','remaining') else [];run([gcc,*args,src.name,'-o','caller-v334.s'],d/'compile.log',d,env);rtl=list(d.glob('*.mach'));require(len(rtl)==1,'RTL');asm=d/'caller-v334.s';run([cand/'bin/das','-F','-C','-O','oracle.dobj',asm],d/'assemble.log',d,env)
        roots=sorted((old/'aap').glob('p10run-*.dobj'));call=next(f for f in roots if 'caller-v334' in f.name);require(len(roots)==4,'root extent');keys=libraries(bits,arch);ar={k:arcs[k] for k in keys};newroots=[d/'oracle.dobj' if f==call else f for f in roots];require(sha(call)==sha(old/'simh'/call.name),'prior root model identity');require(r['models']['aap']['libc_sha256']==ar[keys[0]]['sha256'],'prior libc');run([cand/'bin/dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*newroots,*[prefix/LIB/k for k in keys]],d/'link.log',d,env);addr,link=C['replay'](newroots,ar,d,(),False);identical=True
        for model in ('aap','simh'):
            a=old/model;y=r['models'][model];require(sha(a/'guest.dxr')==y['image_sha256'] and sha(a/'guest.report.txt')==y['report_sha256'] and sha(old/(model+'.log'))==y['log_sha256'],'prior lowering result');require('result=PASS' in (a/'guest.report.txt').read_text(),'prior PASS');identical &= sha(a/'guest.dxr')==link['image_sha256'] and sha(a/'guest.map')==link['map_sha256']
        row=dict(domain='lowering',cell=group+'/'+n,status='IDENTICAL' if identical else 'CHANGED',source_sha256=sha(src),assembly_sha256=sha(asm),object_sha256=sha(d/'oracle.dobj'),rtl_sha256=sha(rtl[0]),old_object_sha256=sha(call),old_assembly_sha256=r['assembly_sha256'],**link)
        if not identical:
            # Some legacy fixtures expect only __test_exit. Preserve that
            # contract instead of inventing a fail_id marker.
            if 'fail_id' in addr:row.update(status='FRESH_PASS',logs=C['execute'](cand/'bin',d,d/'guest.dxr',addr,env,False))
            else:row['status']='REVIEW_REQUIRED'
        return row
    jobs=[(natural,x) for x in prior['rows']]+[(lowering,x) for x in lowerrows]+[(floating,x) for x in fpgrid['rows']]
    state=dict(state='RUNNING',planned=len(jobs),completed=0,counts={},pid=os.getpid());B['atomic_json'](w/'status.json',state)
    def task(j):
        fn,x=j
        try:return fn(x)
        except Exception as e:return dict(domain=fn.__name__,cell=x['cell'],status='FAIL',error=str(e),traceback=traceback.format_exc())
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for x in pool.map(task,jobs):
            rows.append(x);out.write(json.dumps(x,sort_keys=True)+'\n');out.flush();state.update(completed=len(rows),counts=dict(Counter(r['domain']+'/'+r['status'] for r in rows)));B['atomic_json'](w/'status.json',state)
            if len(rows)%50==0 or x['status'] not in ('IDENTICAL','FRESH_PASS'):print(state,x.get('error',''),flush=True)
    bind();r=dict(schema='gcc-pdp6-clean-context-v362',parent_sha256=ANCHORS,script_sha256=sha(__file__),clean_cc1_sha256=cc,generated_sha256=generated,libgcc_sha256=v355['libgcc_sha256'],rows=rows,counts=state['counts'],classification_changed=False,full_qualification_complete=False)
    with a.output.open('x') as f:json.dump(r,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if all(x['status'] in ('IDENTICAL','FRESH_PASS') for x in rows) else 'REVIEW_REQUIRED',report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print(state,flush=True)


if __name__=='__main__':main()
