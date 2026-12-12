#!/usr/bin/env python3
"""Exercise actual lowpart optimizer results through normal target lowering.

A test-only expansion hook uses the actual GCC helper result, never
handwritten replacement target instructions. A separate C oracle
initializes two words and a decoy at physical offset four.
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
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-mem-subreg-expand-rebind-v267.py'))
sha,require=V['sha'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
def cases(baseline):
    rows=[]
    for inner,mode,off,n in (('DI','SI',4,36),('DI','HI',6,18),('DI','QI',7,9),('DI','QI',4,9),('DI','HI',4,18),('SI','QI',1,9),('SI','HI',0,18)):
        for op in ('read','zero','sign') if n<36 else ('read',):
            rows.append(dict(fun='fixup_memory_subreg',inner=inner,mode=mode,off=off,n=n,op=op,source_off=off))
    return rows

def source(rows):
    # Reuse the independent field oracle; put an explicit decoy at
    # the incorrect physical address and verify its preservation.
    s,n=V['source'](rows)
    s=s.replace('field_words[2]','field_words[8]')
    import re
    def add(m):
        return m.group(0)+' field_words[4]=~'+m.group(1)+';'
    s,nrep=re.subn(r'field_words\[1\]=(0[0-7]+U); value_word=0[0-7]+U;',add,s)
    require(nrep==n,'decoy extent')
    s,nrep=re.subn(r'\|\| field_words\[1\]!=(0[0-7]+U)',lambda m:m.group(0)+' || field_words[4]!=~'+m.group(1),s)
    require(nrep==n,'guard extent')
    return s,n

def script(rows,arch,bits,opt):
    s=V['script'](rows,arch,bits,opt)
    old="cmd('set $field=simplify_subreg(%smode,$m,%smode,%d)'%(mode,inner,c['off']))"
    new="cmd('set $sub=gen_rtx_SUBREG(%smode,$m,%d)'%(mode,c['off']))\n        cmd('set $field=fixup_memory_subreg($sub,0,0)')"
    require(s.count(old)==1,'injection anchor')
    s=s.replace(old,new)
    # Force the exact injected word load before any subsequent
    # optimizer can fold a MEM lowpart a second time.
    return s

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','cc1','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    ap.add_argument('--expect-defect',action='store_true')
    a=ap.parse_args();p=a.prefix.resolve();cc=a.cc1.resolve();w=a.work.resolve();w.mkdir()
    require(sha(cc)==a.cc1_sha256,'compiler')
    require(not a.expect_defect,'use v481 host negative control')
    rows=cases(False);src,checks=source(rows)
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def task(j):
        arch,bits,opt=j;name='%s-%d-%s'%j;d=w/name;d.mkdir()
        r=dict(cell=name,status='ERROR')
        try:
            (d/'oracle.c').write_text(src);(d/'probe.gdb').write_text(script(rows,arch,bits,opt))
            with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text();require('DONE %d'%len(rows) in log and 'exited normally' in log and 'Python Exception' not in log and 'Traceback' not in log,'injection completion')
            inject=[l.split()[1:] for l in log.splitlines() if l.startswith('INJECT ')]
            require(len(inject)==len(rows) and {int(x[0]) for x in inject}==set(range(len(rows))),'injection extent')
            objs=[d/'crt.dobj',d/'oracle.dobj']
            for o,s in zip(objs,(ROOT/'support/crt0-upstream-v1.s',d/'oracle.s')):L['run']([p/'bin/das','-F','-C','-O',o,s],o.with_suffix('.log'),env)
            lib=p/'lib/gcc-lib/pdp10-dec-none/3.2';raw='raw72/' if bits==72 else '';keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
            L['run']([p/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs,*[lib/k for k in keys]],d/'link.log',env)
            addr,link=C['replay'](objs,{k:O['archive'](lib/k) for k in keys},d,(),False)
            # First six vectors are gen_lowpart controls. The next
            # vector distinguishes the incorrect CSE EA from the low word.
            expected=(1,7) if a.expect_defect else (0,0)
            logs=guest(p/'bin',d,addr,env,expected,False)
            r.update(status='EXPECTED_DEFECT' if a.expect_defect else 'PASS',expected=list(expected),checks=checks,injections=inject,source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'),objects=[sha(o) for o in objs],**link,**logs)
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        print(name,r['status'],r.get('error',''),flush=True)
        return r
    jobs=[(arch,bits,opt) for arch in ('base','pdp6') for bits in (71,72) for opt in ('O0','O1','O2','Os')]
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(task,jobs))
    require(sha(cc)==a.cc1_sha256,'compiler drift')
    counts=Counter(r['status'] for r in out)
    result=dict(schema='gcc-pdp6-fixup-subreg-guest-v487',compiler_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,results=out,counts=dict(counts),planned=len(jobs),model_runs=2*sum(v for k,v in counts.items() if k!='ERROR'),positive_checks=2*sum(r['checks'] for r in out if r['status']=='PASS'),full_context_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',dict(counts),result['positive_checks'],flush=True)
    require(counts=={('EXPECTED_DEFECT' if a.expect_defect else 'PASS'):len(jobs)},'review required')
if __name__=='__main__':main()
