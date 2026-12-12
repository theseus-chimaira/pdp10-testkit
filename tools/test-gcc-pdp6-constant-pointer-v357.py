#!/usr/bin/env python3
"""Bounded regression of the symbolic pointer LH specialization.

Compare the four optimization levels on both ABIs and architectures.
Use an independent link replay and both guest models. Retain the
candidate as private until symbolic relocation contexts are qualified.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/compare-gcc-pdp6-installed-v325.py'))
O,C,require,run=(V[k] for k in ('O','C','require','run'))
LIB=Path(V['LIB'])
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
PARENT='4b44ba3a230e2123abbcb8cb08c33e86200f8fcd28a7733a0bfb942a1d64b385'
CC1='8c2204094fc03e71d612c59de56b54d0fc92f973427b718af7a91e92f47a8fae'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir()
    m=M/'PDP6-GCC-PHASE-G-DELTA-PRICE-20261208-V356.json';require(sha(m)==PARENT,'parent');r=json.loads(m.read_text());old=Path.home()/'tmp/gcc-phase-g-clean-v354-r3.jcIErC48';oldp=old/'prefix-v354';require(sha(old/'natural-delta.json')=='73b16e37a3006c5a10f2cbf478a43761af73d79c131bf8999a52b425bc143e88','natural evidence');prior={x['cell']:x for x in json.loads((old/'natural-delta.json').read_text())['rows']};fixture=ROOT/'tests/semantic/regression/gcc-stack-pointer-insert-v60t.c';source_hash=sha(fixture)
    def bind():
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(CC1 if k.endswith('/cc1') else h) and sha(oldp/k)==(r['candidate_cc1_sha256'] if k.endswith('/cc1') else h),'install '+k)
        for k,h in r['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==sha(oldp/'bin'/k)==h,'tool '+k)
        require(sha(fixture)==source_hash,'fixture drift')
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    for x in (cand,oldp):require(Path(subprocess.check_output([x/'bin/pdp10-dec-none-gcc','-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(x/LIB/'cc1').resolve(),'compiler selection')
    roots=[old/'natural-delta'/n for n in ('crt.dobj','abort.dobj')];jobs=[(b,a,o) for b in (71,72) for a in ('base','pdp6') for o in ('O0','O1','O2','Os')]
    def task(j):
        bits,arch,opt=j;n='%d-%s-%s'%j;d=w/n;d.mkdir();cell='main-candidate-'+n+'-gcc-stack-pointer-insert-v60t';raw='raw72/' if bits==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'];arcs={k:O['archive'](prefix/LIB/k) for k in keys};row=dict(cell=cell,source_sha256=source_hash)
        for label,pfx in (('baseline',oldp),('candidate',cand)):
            t=d/label;t.mkdir();(t/'oracle.c').write_bytes(fixture.read_bytes());args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s'];e=dict(env,PDP10_PREFIX=str(pfx));run([pfx/'bin/pdp10-dec-none-gcc',*args],t/'compile.log',t,e);run([pfx/'bin/das','-B','-F','-C','-o','oracle.dobj','oracle.s'],t/'assemble.log',t,e);obj=t/'oracle.dobj';rr=[roots[0],obj,roots[1]];run([prefix/'bin/dlink','--integer-abi=%d'%bits,'-b','1000','-o',t/'guest.dxr','-M',t/'guest.map',*rr,*[prefix/LIB/k for k in keys]],t/'link.log',t,e);addr,link=C['replay'](rr,arcs,t,(),False);objects,_,defs=O['resolve']([O['object_data'](O['words'](f)) for f in rr],arcs);tw,dw,bw,_,_=O['replay_image'](objects,defs,0o1000);o=O['object_data'](O['words'](obj));logs=C['execute'](prefix/'bin',t,t/'guest.dxr',addr,e,False);steps=int((t/'aap.log').read_text().splitlines()[0].split()[-1]);row[label]=dict(**link,**logs,object_sha256=sha(obj),assembly_sha256=sha(t/'oracle.s'),text_words=len(o['text']),image_words=[tw,dw,bw],steps=steps)
            if label=='baseline' and cell in prior:
                q=prior[cell];require(all(row[label][k]==q[k] for k in ('object_sha256','image_sha256','map_sha256','steps')),'baseline delta identity '+cell)
        row.update(status='PASS',text_delta=row['candidate']['text_words']-row['baseline']['text_words'],resident_delta=sum(row['candidate']['image_words'])-sum(row['baseline']['image_words']),steps_delta=row['candidate']['steps']-row['baseline']['steps']);print(n,row['text_delta'],row['resident_delta'],row['steps_delta'],flush=True);return row
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    bind();out=dict(schema='gcc-pdp6-constant-pointer-v357',parent_sha256=PARENT,script_sha256=sha(__file__),candidate_cc1_sha256=CC1,baseline_cc1_sha256=r['candidate_cc1_sha256'],rows=rows,counts=dict(profiles=len(rows),model_runs=4*len(rows),resident_delta=sum(x['resident_delta'] for x in rows),steps_delta=sum(x['steps_delta'] for x in rows),larger_cells=sum(x['resident_delta']>0 for x in rows),slower_cells=sum(x['steps_delta']>0 for x in rows)),classification_changed=False,full_qualification_complete=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',out['counts'],flush=True)


if __name__=='__main__':main()
