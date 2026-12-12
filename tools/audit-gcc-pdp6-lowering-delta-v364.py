#!/usr/bin/env python3
"""Rebind v334 lowering with the original p10run assembler invocation.

The v362 -F -C -O assembly profile was not equivalent to p10run -c.
Restore the original command and expectation set, including fixtures
with only __test_exit. Compare independent images before fresh runs.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-clean-context-v362.py'))
O,C,B,LIB,require,run=(V[k] for k in ('O','C','B','LIB','require','run'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
CONTEXT='4bbb7d9e4ed688298482dba7f2f6dad2100de139c83616b1b503c5cb8b968b65'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir();cw=cand.parent
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    lower=load(M/'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json',V['ANCHORS']['PDP6-GCC-PHASE-G-STATIC-20261208-V334.json']);sel=load(M/'PDP6-GCC-PHASE-G-POINTER-SELECTION-20261208-V360.json',V['ANCHORS']['PDP6-GCC-PHASE-G-POINTER-SELECTION-20261208-V360.json']);ctx=load(cw/'context-v362.json',CONTEXT);rows={x['cell']:x for x in ctx['rows'] if x['domain']=='lowering'};require(len(rows)==130,'lowering extent')
    def bind():
        for k,h in sel['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(ctx['clean_cc1_sha256'] if k.endswith('/cc1') else h),'install '+k)
        for k,h in sel['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    arcs={k.removeprefix(str(LIB)+'/'):O['archive'](prefix/k) for k in sel['installed_sha256'] if k.startswith(str(LIB)+'/') and k.endswith('.a')};lw=Path(lower['work'])/'lowering'
    def task(r):
        n=r['group']+'/'+r['cell'];d=w/n;d.mkdir(parents=True);old=lw/n;cur=cw/'context-v362/lowering'/n;x=rows[n];row=dict(cell=n,status='FAIL')
        try:
            require(sha(cur/'caller-v334.s')==x['assembly_sha256'] and sha(old/'caller-v334.s')==r['assembly_sha256'],'assembly identity');roots=sorted((old/'aap').glob('p10run-*.dobj'));require(len(roots)==4,'root extent');call=next(f for f in roots if 'caller-v334' in f.name)
            for f in roots:require(sha(f)==sha(old/'simh'/f.name),'historical root identity')
            run([cand/'bin/pdp10-dec-none-as','-c','-o',d/'old.dobj',old/'caller-v334.s'],d/'old-as.log',d,env);require(sha(d/'old.dobj')==sha(call),'historical assembler command mismatch')
            run([cand/'bin/pdp10-dec-none-as','-c','-o',d/'oracle.dobj',cur/'caller-v334.s'],d/'as.log',d,env)
            arch=r['cell'].split('-')[-2];bits=next((int(v) for v in r['cell'].split('-') if v in ('71','72')),71);raw='raw72/' if bits==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'];ar={k:arcs[k] for k in keys};require(r['models']['aap']['libc_sha256']==ar[keys[0]]['sha256'],'libc identity')
            nr=[d/'oracle.dobj' if f==call else f for f in roots];run([cand/'bin/dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*nr,*[prefix/LIB/k for k in keys]],d/'link.log',d,env);addr,link=C['replay'](nr,ar,d,(),False)
            oa={s:int(v,8) for s,v in (l.split() for l in (old/'aap/guest.map').read_text().splitlines())};markers=[];identical=True
            for model in ('aap','simh'):
                z=old/model;y=r['models'][model];require(sha(z/'guest.dxr')==y['image_sha256'] and sha(z/'guest.report.txt')==y['report_sha256'] and sha(old/(model+'.log'))==y['log_sha256'],'prior model');report=(z/'guest.report.txt').read_text();require('result=PASS' in report and 'rc=0' in report and (z/'guest.out').read_text().strip() in report,'prior result');identical &= sha(z/'guest.dxr')==link['image_sha256'] and sha(z/'guest.map')==link['map_sha256']
            al=(old/'aap/guest.out').read_text();require(re.search(r'^P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*$',al,re.M),'prior HALT');matches=re.findall(r'^P10RUN_WORD_V1 (\d+) ([0-7]{6}) ([0-7]{12})$',al,re.M);require(len(matches) in (1,2),'prior marker extent');require(matches[0]==('0','%06o'%oa['__test_exit'],'000000000000'),'prior exit');markers.append('__test_exit')
            if len(matches)==2:require(matches[1]==('1','%06o'%oa['fail_id'],'000000000000'),'prior fail marker');markers.append('fail_id')
            row.update(**link,object_sha256=sha(d/'oracle.dobj'),old_object_sha256=sha(call),assembly_sha256=x['assembly_sha256'],markers=markers,object_identical=sha(d/'oracle.dobj')==sha(call),status='IDENTICAL' if identical else 'FRESH_PASS')
            if not identical:
                req=d/'batch-v364.txt';req.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%(d/'guest.dxr','\n'.join('%o'%addr[k] for k in markers)));run([cand/'bin/pdp6-aap-batch-v1',req],d/'aap.log',d,env);run([cand/'bin/dxrconvert','--simh','-b','1000','--no-go',d/'guest.dxr',d/'guest.simh'],d/'convert.log',d,env);ini=d/'guest.ini';ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%(d/'guest.simh')+''.join('echo CHECK %s\nexamine %o\n'%(k,addr[k]) for k in markers)+'quit\n');run([cand/'bin/pdp6',ini],d/'simh.log',d,env);al=(d/'aap.log').read_text().splitlines();sl=(d/'simh.log').read_text();require(re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',al[0]) and 'HALT instruction, PC: 000000' in sl,'guest HALT')
                for i,k in enumerate(markers):require(al[i+1]=='P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) and re.search(r'^CHECK '+k+r'\s*\n0*%o:\s+000000000000\s*$'%addr[k],sl,re.M),'guest marker '+k)
                row['logs']={k:sha(d/(k+'.log')) for k in ('aap','simh')}
        except Exception as e:row.update(status='FAIL',error=str(e),traceback=traceback.format_exc())
        return row
    state=dict(state='RUNNING',planned=130,completed=0,counts={},pid=os.getpid());B['atomic_json'](w/'status.json',state);out=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for x in pool.map(task,lower['lowering']['rows']):
            out.append(x);state.update(completed=len(out),counts=dict(Counter(r['status'] for r in out)));B['atomic_json'](w/'status.json',state);print(x['cell'],x['status'],x.get('error',''),flush=True)
    bind();report=dict(schema='gcc-pdp6-lowering-delta-v364',context_sha256=CONTEXT,script_sha256=sha(__file__),candidate_cc1_sha256=ctx['clean_cc1_sha256'],rows=out,counts=state['counts'],classification_changed=False,full_lowering_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if not state['counts'].get('FAIL') else 'REVIEW_REQUIRED',report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print(state,flush=True)


if __name__=='__main__':main()
