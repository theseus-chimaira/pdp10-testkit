#!/usr/bin/env python3
"""Reach residual lowering generators naturally and execute checked results.

Compile the original and expanded residual fixtures with installed v382
and its private observer. Compare exact assembly, reconstruct links and
reuse only exact qualified image evidence. Do not equate observed returns with complete
operand coverage or assert that absent generators are unreachable.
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
import re
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-clean-context-v362.py'))
O,C,B,LIB,require,run=(V[k] for k in ('O','C','B','LIB','require','run'))
PARENT='56a9964e40e528d0c8b318b6f4a18bc8716df7da40717f3e07178317e79d9fce'
CLEAN='32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    prior=load(M/'PDP6-GCC-PHASE-G-LOWERING-REACH-20261208-V371.json',PARENT)
    clean=load(M/'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json',CLEAN)
    ins=load(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261208-V389.json','a68d800885255d7333e58a525cb3fcc96b991fa394c9ce9ef6a8ac37c009db49')
    cw=Path(ins['work']);cand=prefix;observer=cw/'observer-v390';gcc=cand/'bin/pdp10-dec-none-gcc'
    fixture={n:ROOT/('tests/semantic/regression/gcc-pdp6-lowering-residual-v%d.c'%n) for n in (372,373)}
    hashes={372:'f9af509072bfa4e4f65cd96303a5030d56cd4ce7c3a7dea06c70cc9f797f45ca',373:'f61e06ffb9de18e176b8a55ac7d1f47983cf28558c64df1c3e9ee17a602995d5'}
    old=load(Path(prior['work'])/'reach-v371.json',prior['reports']['reach-v371.json']);codes={g['code'] for g in old['groups']};missing={g['code'] for g in old['groups'] if not g['nonnull_returns']};require(len(codes)==104 and len(missing)==36,'old extent')
    r372=load(M/'PDP6-GCC-PHASE-G-LOWERING-RESIDUAL-20261208-V372.json','676b0d918fee9edfedb9ef4eb8243101574b251d8a0903b7a165674f13b429b9')
    q372=load(Path(r372['report']),r372['report_sha256'])
    q373=load(cw/'signed.json',ins['reports']['signed.json'])
    prior_rows={372:{r['cell']:r for r in q372['rows']},373:{r['cell'].removeprefix('residual-'):r for r in q373['rows'] if r['cell'].startswith('residual-')}}
    require(all(len(r)==16 for r in prior_rows.values()),'prior extent')
    prior_dirs={372:Path(r372['report']).parent/'guests-r4',373:cw/'signed'}
    def bind():
        for k,h in ins['files'].items():require(sha(prefix/k)==h,'install '+k)
        for k,h in ins['tool_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool '+k)
        require(sha(observer/'cc1')=='ebabd25fd185050ecaa942f877ed1d7b69ba1e124034b9e5c7cf4ff3006fcecc','observer')
        require(all(sha(fixture[n])==h for n,h in hashes.items()),'fixture identity')
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    obs=[gcc,'-B'+str(observer)+'/'];require(Path(subprocess.check_output([*obs,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(observer/'cc1').resolve(),'observer selection')
    require(Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(cand/LIB/'cc1').resolve(),'plain compiler')
    crt=ROOT/'support/crt0-upstream-v1.s';abort=ROOT/'support/abort-v1.s';require(abort.is_file(),'abort support')
    for s in (crt,abort):run([prefix/'bin/das','-B','-F','-C','-o',w/(s.stem+'.dobj'),s],w/(s.stem+'.log'),w,env)
    arcs={k.removeprefix(str(LIB)+'/'):O['archive'](prefix/k) for k in ins['files'] if k.startswith(str(LIB)+'/') and k.endswith('.a')}
    jobs=[(n,bits,arch,opt) for n in (372,373) for bits in (71,72) for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]
    def task(j):
        version,bits,arch,opt=j;n='%d-%s-%s'%(bits,arch,opt);d=w/('%d-'%version+n);d.mkdir();row=dict(cell=n,fixture=version,status='FAIL')
        try:
            (d/'oracle.c').write_bytes(fixture[version].read_bytes());args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-ffreestanding','-S','oracle.c','-o','oracle.s'];run([gcc,*args],d/'compile.log',d,env);(d/'oracle.s').rename(d/'plain.s');run([*obs,*args],d/'trace.log',d,env);require(sha(d/'oracle.s')==sha(d/'plain.s'),'observer output');counts=Counter()
            for l in (d/'trace.log').read_text().splitlines():
                if l.startswith('LOWER370 '):
                    m=re.fullmatch(r'LOWER370 (\d+) ([01])',l);require(m is not None,'event format');c,v=map(int,m.groups());require(c in codes,'code');counts[c,v]+=1
            row.update(assembly_sha256=sha(d/'oracle.s'),trace_sha256=sha(d/'trace.log'),counts=[[c,v,n] for (c,v),n in sorted(counts.items())],new_generators=sorted(c for c in missing if counts[c,1]))
            run([prefix/'bin/das','-B','-F','-C','-o','oracle.dobj','oracle.s'],d/'assemble.log',d,env);raw='raw72/' if bits==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'];roots=[w/(crt.stem+'.dobj'),d/'oracle.dobj',w/(abort.stem+'.dobj')];run([prefix/'bin/dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[prefix/LIB/k for k in keys]],d/'link.log',d,env);addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,(),False);row.update(**link,object_sha256=sha(d/'oracle.dobj'));ref=prior_rows[version][n];refdir=prior_dirs[version]/(n if version==372 else 'residual-'+n)
            require(ref['status']=='PASS' and sha(refdir/'guest.dxr')==ref['image_sha256'] and sha(refdir/'guest.map')==ref['map_sha256'],'prior image')
            for model in ('aap','simh'):require(sha(refdir/(model+'.log'))==ref['logs'][model+'_log_sha256'],'prior log')
            identical=all(link[k]==ref[k] for k in ('image_sha256','map_sha256'))
            logs=C['verify_logs'](refdir,addr,0) if identical else C['execute'](prefix/'bin',d,d/'guest.dxr',addr,env,False)
            row.update(logs=logs,status='PASS',identical=identical)
        except Exception as e:row.update(error=str(e),traceback=traceback.format_exc())
        return row
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task,jobs):rows.append(r);print(r['fixture'],r['cell'],r['status'],r.get('new_generators'),r.get('error',''),flush=True)
    bind();ok=[r for r in rows if r['status']=='PASS'];new=sorted({c for r in ok for c in r['new_generators']});out=dict(schema='gcc-pdp6-system-lowering-v390',parent_sha256=PARENT,clean_sha256=CLEAN,candidate_cc1_sha256=ins['compiler_sha256'],observer_sha256=sha(observer/'cc1'),script_sha256=sha(__file__),fixture_sha256=hashes,rows=rows,counts=dict(Counter(r['status'] for r in rows)),new_generators=new,remaining_generators=sorted(missing-set(new)),fresh_model_runs=2*sum(not r['identical'] for r in ok),retained_model_runs=2*sum(r['identical'] for r in ok),classification_changed=False,acceptance_complete=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',out['counts'],'new',new,'remaining',len(out['remaining_generators']),flush=True)
    require(len(ok)==len(jobs),'residual lowering failures')


if __name__=='__main__':main()
