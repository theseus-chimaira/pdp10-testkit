#!/usr/bin/env python3
"""Rebind measured final printer lengths after frozen pointer expansion changes.

Reuse the original 52 profile sources, plus one changed natural cell per
architecture/ABI/optimization bucket not represented by a changed profile.
Compare the traced assembly with uninstrumented output and actual DOBJ.
Keep previous classification, and do not claim universal length coverage.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-length-rebind-v283.py'))
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-pointer-selection-v359.py'))
require=R['require'];B=V['B'];LIB=V['LIB']
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ANCHORS={
 'PDP6-GCC-PHASE-G-FINAL-LENGTH-20261208-V349.json':'2ff4e5aea72810ae78f329a46a48fe517177085e7e47b21adee2489adb3859a5',
 'PDP6-GCC-PHASE-G-NATURAL-PRODUCER-20261208-V346.json':'f808b2ce33370a20db58fb7efcbb9c3775c4e92712a24793d09085f78632f2a4',
 'PDP6-GCC-PHASE-G-POINTER-SELECTION-20261208-V360.json':'0cf0c1b69599c60e23374669164f2f36763bb1fa445722f3c1062ad0eeb4f950',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
}
CC='369d69ba7abc9622ad15ffd88d5166dad1f747905a10feea2c984f5af7c25437'
FINAL='f4b555f4b74b1824023461796a0b661a81c10a05c6f0bd9d884f864684b67fb9'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir();cc=cand/LIB/'cc1';gcc=cand/'bin/pdp10-dec-none-gcc'
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    old,prod,sel,nat=[load(M/n,h) for n,h in ANCHORS.items()];ow=Path(old['work']);pw=Path(prod['work']);sw=Path(sel['work']);history=load(ow/'length.json',old['report_sha256']);prows={x['cell']:x for x in load(pw/'result.json',prod['report_sha256'])['rows']};srows={x['cell']:x for x in load(sw/'selection.json',sel['reports']['selection.json'])['rows']};meta={x['cell']:x for x in load(Path(nat['work'])/'linked.json',nat['reports']['linked.json'])['rows']};require(len(prows)==len(srows)==len(meta)==924 and set(prows)==set(srows)==set(meta),'natural extent')
    def bind():
        for k,h in sel['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(CC if k.endswith('/cc1') else h),'install '+k)
        for k,h in sel['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
        require(sha(cc)==CC==sha(cand.parent/'build-v361/gcc/cc1'),'compiler');require(sha(cand.parent/'source-v361/gcc/final.c')==FINAL,'final source');require(sha(cand.parent/'source-v361/gcc/config/pdp10/pdp10.c')==sel['candidate_source_sha256'],'backend')
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    jobs=[];seen=set();covered=set();template=None
    def bucket(n):z=meta[n];return z['arch'],z['bits'],z['opt']
    for x in history['rows']:
        kind,n=x['kind'],x['cell'];d=ow/'audit'/kind/n;require(x['status']=='PASS_OBSERVED' and not x['under'] and not x['over'],'old profile');require(all(sha(d/f)==x[k] for f,k in [('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('root.dobj','object_sha256'),('trace.log','trace_sha256'),('boundaries.json','boundaries_sha256')]),'old artifacts '+n);t=(d/'trace.gdb').read_text();pre=t[:t.index('\nrun ')+1];require(template is None or pre==template,'printer breakpoint mismatch');template=pre;jobs.append((kind,n,d,x))
        if kind=='natural':
            seen.add(n)
            if srows[n]['assembly_sha256']!=prows[n]['assembly_sha256']:covered.add(bucket(n))
    require(len(jobs)==52 and len(seen)==28,'old profile extent');extras={}
    for n,x in srows.items():
        key=bucket(n)
        if key in covered or n in seen or x['assembly_sha256']==prows[n]['assembly_sha256']:continue
        if key not in extras or prows[n]['annotation_records']<prows[extras[key]]['annotation_records']:extras[key]=n
    for n in sorted(extras.values()):jobs.append(('natural',n,sw/'audit'/n,None))
    state=dict(state='RUNNING',planned=len(jobs),completed=0,passed=0,failed=0,pid=os.getpid());B['atomic_json'](w/'status.json',state)
    def task(j):
        kind,n,s,x=j;d=w/kind/n;d.mkdir(parents=True);r=dict(kind=kind,cell=n,status='FAIL')
        try:
            src=s/'oracle.c';(d/'oracle.c').write_bytes(src.read_bytes())
            if kind=='historical':
                cmd=shlex.split((s/'trace.gdb').read_text().split('\nrun ',1)[1].strip());require(sha(src)==x['source_sha256'],'source')
            else:
                z=meta[n];q=srows[n];require(sha(src)==q['source_sha256'],'source');flags=['-march='+z['arch'],'-mlong-long-%dbit'%z['bits'],'-'+z['opt'],'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s'];driver=subprocess.check_output([gcc,'-###',*flags],cwd=d,env=env,stderr=subprocess.STDOUT,text=True,timeout=60);cmds=[shlex.split(l) for l in driver.splitlines() if l.startswith(' ') and '/cc1' in l];require(len(cmds)==1 and Path(cmds[0][0]).resolve()==cc.resolve(),'driver');cmd=cmds[0][1:]
            (d/'command.json').write_text(json.dumps([str(cc),*cmd])+'\n');(d/'trace.gdb').write_text(template+'run '+shlex.join(cmd)+'\n')
            with (d/'plain.log').open('wb') as f:subprocess.run([cc,*cmd],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            (d/'oracle.s').rename(d/'plain.s')
            with (d/'trace.log').open('wb') as f:subprocess.run(['gdb','-nx','-batch','-x','trace.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=360)
            t=(d/'trace.log').read_text();require('exited normally' in t and 'Python Exception' not in t and 'Traceback' not in t,'trace completion');require(sha(d/'oracle.s')==sha(d/'plain.s'),'observer changed assembly');rows=R['trace'](d);require(rows,'no boundaries');(d/'boundaries.json').write_text(json.dumps(rows,sort_keys=True)+'\n')
            with (d/'as.log').open('wb') as f:subprocess.run([cand/'bin/das','-B','-F','-C','-o','root.dobj','oracle.s'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
            if kind=='natural':require(sha(d/'oracle.s')==q['assembly_sha256'] and sha(d/'root.dobj')==q['object_sha256'],'selected candidate output')
            under=[z for z in rows if z['final_length']<z['emitted']];over=[z for z in rows if z['final_length']>z['emitted']];r.update(status='PASS_OBSERVED' if not under and not over else 'LENGTH_DELTA',calls=len(rows),under=len(under),over=len(over),under_examples=under[:12],over_examples=over[:12],source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'root.dobj'),trace_sha256=sha(d/'trace.log'),boundaries_sha256=sha(d/'boundaries.json'),lengths=[[list(k),v] for k,v in sorted(Counter((z['code'],z['alternative'],z['length'],z['final_length'],z['emitted'],z['variable']) for z in rows).items())])
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        return r
    rows=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);state.update(completed=len(rows),passed=sum(x['status']=='PASS_OBSERVED' for x in rows),failed=sum(x['status']!='PASS_OBSERVED' for x in rows));B['atomic_json'](w/'status.json',state);print(r['kind'],r['cell'],r['status'],r.get('calls'),r.get('error',''),flush=True)
    bind();out=dict(schema='gcc-pdp6-length-delta-v363',parent_sha256=ANCHORS,script_sha256=sha(__file__),candidate_cc1_sha256=CC,rows=rows,counts=dict(Counter(x['status'] for x in rows)),calls=sum(x.get('calls',0) for x in rows),under=sum(x.get('under',0) for x in rows),over=sum(x.get('over',0) for x in rows),extra_profiles=len(extras),classification_changed=False,full_length_complete=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    state.update(state='COMPLETE' if state['failed']==0 else 'REVIEW_REQUIRED',report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print('RESULT',out['counts'],out['calls'],out['under'],out['over'],flush=True)


if __name__=='__main__':main()
