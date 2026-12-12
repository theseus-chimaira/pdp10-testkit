#!/usr/bin/env python3
"""Check ordered watched-core requests for every accepted byte context.

Retain the independent v277 result oracle and mark only the emitted
instruction sequence. The watched domain includes the data, guard
words and pointer slot, not instruction fetches or literal-pool reads.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-byte-memory-exec-v277.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,L,guest=V['C'],V['L'],V['guest']
DATA=V['DATA']
MARK=DATA+16
def anchored(p,h):
    require(sha(p)==h,'anchor '+str(p));return load(p)

def harness(group):
    # Reuse the full-register/result oracle. Add markers only at the
    # unique sequence insertion point of each one-vector harness.
    out=['.equ bitdata,030000','.text','.globl main','main:']
    wanted=[];indices=[]
    for i,c,seq in group:
        for vector in V['vectors'](c):
            text=V['E']['harness'](seq,[vector],False)
            require(text.count(seq)==1,'sequence insertion')
            text=text.replace(seq,' setom 0%o\n'%MARK+seq+' setzm 0%o\n'%MARK,1)
            lines=text.splitlines()
            end=lines.index(' setzm fail_id')
            for line in lines[3:end]:
                if line.startswith(' movei 0,'):
                    line=' movei 0,%o'%(len(wanted)+1)
                out.append(line)
            # LDB/DPB take a local pointer from the AC, literal pool
            # or memory slot. Increment is in the AC for PRE_INC.
            # DPB performs a destructive read/write of the target word.
            requests=[]
            if c['shape'] in ('slot','indirect'):requests.append([DATA+3,1,0])
            requests.append([DATA,1,int(c['code']==48)])
            wanted.append(requests);indices.append(i)
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',wanted,indices

def inspect(text,wanted):
    groups=[];active=None
    for line in text.splitlines():
        if not line.startswith('WATCH202 '):continue
        _,a,r,w=line.split();a=int(a,8);r=int(r);w=int(w)
        if a==MARK:
            require((r,w)==(1,1),'marker request')
            if active is None:active=[]
            else:groups.append(active);active=None
        elif active is not None:active.append([a,r,w])
    require(active is None and len(groups)==len(wanted),'marker extent')
    mismatch=[(i,x,y) for i,(x,y) in enumerate(zip(groups,wanted)) if x!=y]
    require(not mismatch,'request delta '+str(mismatch[:4]))
    return groups

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    sys=anchored(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    ctx=anchored(M/'PDP6-GCC-PHASE-G-CONTEXT-20261209-V464.json','3cd5a60aebd7d71a271100bbd7c9651a490882ed87e726ccc14bdfc931d6e8c2')
    cc=p/V['T']['LIB']
    def bind():
        require(sha(cc)==sys['compiler_sha256'],'compiler')
        for k,h in sys['files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    oldreport=load(a.prior/'../byte-requests-v467.json')
    require(oldreport['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-byte-requests-v467.py') and oldreport['compiler_sha256']==sha(cc),'prior runner')
    require(oldreport['counts']=={'FAIL':128} and all(r['error']=='marker request' for r in oldreport['rows']),'prior failure scope')
    cv=ctx['reports']['acceptance-v463'];prior=anchored(Path(cv['path']),cv['sha256'])
    b=ctx['reports']['byte-v462'];byte=anchored(Path(b['path']),b['sha256'])
    rv=ctx['reports']['dynamic-v459'];replay=anchored(Path(rv['path']),rv['sha256'])
    require(sha(ROOT/'tools'/b['script'])==b['script_sha256'] and byte['oracle_sha256']==sha(ROOT/'tools/test-gcc-pdp6-byte-memory-exec-v277.py'),'oracle')
    bo=anchored(M/'PDP6-GCC-BOOLEAN-MEMORY-20261207-V256.json','2693d0746fc13ce5e3f47576ca4e038caff82ed4b2762694133bacbea5765f37')
    model=bo['observer'];ob=Path.home()/'tmp/gcc-boolean-v256.gZoM8oKL/boolean-v256/observer'
    for k,h in model['input_sha256'].items():require(sha(ROOT.parent/k)==h,'observer input '+k)
    exe=ob/'pdp6-aap-watch-v202'
    for f,k in ((exe.name,'observer_sha256'),('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v202.c','adapter_sha256')):require(sha(ob/f)==model[k],'observer '+f)
    family='byte-memory-length-v277-v297'
    contexts={(r['profile'],r['index']):r for r in prior['context_rows'] if r['family']==family and r['status']=='PRINTER_OBSERVED'}
    require(len(contexts)==696,'context extent')
    groups=[r for r in byte['rows'] if not r['negative']]
    require(len(groups)==128,'group extent')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def task(r):
        name=r['cell'];d=w/name;d.mkdir()
        result=dict(cell=name,profile=r['profile'],indices=r['indices'],status='FAIL')
        try:
            require(r['status']=='PASS','prior guest')
            group=[]
            for i in r['indices']:
                x=contexts[r['profile'],i];f=Path(ctx['work'])/'dynamic-v459'/family/r['profile']/('seq-%03d.s'%i)
                require(sha(f)==x['sequence_sha256'],'sequence identity')
                group.append((i,x['operand'],f.read_text()))
            text,wanted,indices=harness(group)
            require(len(wanted)==r['checks'],'vector extent')
            previous=a.prior/name
            src=d/'oracle.s';src.write_text(text)
            require(src.read_bytes()==(previous/'oracle.s').read_bytes(),'exact executed source')

            objs=[]
            for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%i);L['run']([p/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objs.append(obj)
            L['run']([p/'bin/dlink','--integer-abi='+r['profile'].split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False);require(max(addr.values())<DATA,'image extent')
            for filename in ('0.dobj','1.dobj','guest.dxr','guest.map'):
                require(sha(d/filename)==sha(previous/filename),'exact executed image '+filename)
            logs=guest(p/'bin',previous,addr,env,(0,0),True)
            log=d/'watch.log';log.write_bytes((previous/'watch.log').read_bytes())
            # The prior watch observer was executed with the exact source
            # and verified full result markers. Only its marker parser
            # failed. Validate the raw recorded trace, not a new oracle.
            batch=(previous/'batch-v196.txt').read_text().splitlines()
            require(batch==['P10RUN_BATCH_V1',str(previous/'guest.dxr'),'1000','1000','100000000',*['%o'%addr[k] for k in ('__test_exit','fail_id')]],'observer batch')

            raw=log.read_text()
            require('P10RUN_STOP_V1 HALT' in raw and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in raw for i,k in enumerate(('__test_exit','fail_id'))),'observer result')
            observed=inspect(raw,wanted)
            lines=raw.splitlines();pos=next(i for i,l in enumerate(lines) if l.startswith('WATCH202 %06o '%MARK))
            require(lines[pos+1].startswith('WATCH202 '),'active request')
            neg={'extra':lines[:pos+1]+['WATCH202 %06o 1 0'%DATA]+lines[pos+1:],
                 'missing':lines[:pos+1]+lines[pos+2:]}
            if len(wanted[0])>1:neg['reordered']=lines[:pos+1]+[lines[pos+2],lines[pos+1]]+lines[pos+3:]
            negatives={}
            for n,ls in neg.items():
                f=d/(n+'.log');f.write_text('\n'.join(ls)+'\n')
                try:inspect(f.read_text(),wanted)
                except ValueError:pass
                else:raise ValueError('negative accepted '+n)
                negatives[n]=sha(f)
            result.update(status='PASS',intervals=len(wanted),requests=sum(map(len,observed)),groups=observed,vector_indices=indices,source_sha256=sha(src),objects=[sha(o) for o in objs],watch_sha256=sha(log),negative_sha256=negatives,**link,**logs)
        except Exception as e:result.update(error=str(e),traceback=traceback.format_exc())
        print(result['status'],name,result.get('intervals'),result.get('error',''),flush=True)
        return result
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(task,groups):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
    bind()
    passed=[r for r in rows if r['status']=='PASS']
    result=dict(schema='gcc-pdp6-byte-requests-v468',compiler_sha256=sha(cc),script_sha256=sha(__file__),context_sha256=cv['sha256'],byte_sha256=b['sha256'],observer_sha256=model['observer_sha256'],rows=rows,counts=dict(Counter(r['status'] for r in rows)),contexts=sum(len(r['indices']) for r in passed),intervals=sum(r['intervals'] for r in passed),requests=sum(r['requests'] for r in passed),negative_controls=sum(len(r['negative_sha256']) for r in passed),fresh_model_runs=0,validated_v467_model_runs=2*len(passed),prior_report_sha256=sha(a.prior/'../byte-requests-v467.json'),scope='watched data and pointer core words only',full_context_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',result['counts'],result['contexts'],result['intervals'],result['requests'],result['negative_controls'],flush=True)
    require(len(passed)==128,'review required')
if __name__=='__main__':main()
