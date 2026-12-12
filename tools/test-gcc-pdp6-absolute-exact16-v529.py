#!/usr/bin/env python3
"""Check exact16 integer-to-pointer constants through real C lowering.

Use the target's local encoded-pointer ABI, as used in the typed-wrap
tests. Independent host field arithmetic initializes and checks both
physical words. The numeric pointer constant itself is not a word EA.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
WORD=(1<<36)-1
DATA=0o30000
CCBASE='85ca282cf72c0f0b3c4f6e7b41f220090bb3a046111a4216bcce172c0cf81dd5'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def lit(x):return '0%012oUL'%(x&WORD)

def source():
    shapes=((1,0),(1,20),(1,35),(16,2),(16,20))
    s=['typedef signed int S16 __attribute__((size(16)));',
       'typedef unsigned int U16 __attribute__((size(16)));',
       'volatile unsigned fail_id;',
       '#define NI __attribute__((noinline))',
       '#define WORD0 (*(volatile unsigned long *)0%oUL)'%DATA,
       '#define WORD1 (*(volatile unsigned long *)0%oUL)'%(DATA+1),
       '#define GUARD (*(volatile unsigned long *)0%oUL)'%(DATA+2)]
    cases=[]
    for size,pos in shapes:
        ptr=((36-pos-size)<<30)|(size<<24)|DATA
        for vol in (0,1):
            v='volatile ' if vol else ''
            name='v%d_%d_%d'%(size,pos,vol)
            s+=['static int NI ls_%s(void) { return (int)*(%sS16 *)%s; }'%(name,v,lit(ptr)),
                'static unsigned NI lu_%s(void) { return (unsigned)*(%sU16 *)%s; }'%(name,v,lit(ptr)),
                'static void NI st_%s(unsigned x) { *(%sU16 *)%s=(U16)x; }'%(name,v,lit(ptr))]
            for value in (0,1,32767,32768,32769,65535):
                before=(0o525252525252<<36)|0o252525252525
                mask=65535<<(72-pos-16);pair=(before&~mask)|(value<<(72-pos-16))
                signed=value-65536 if value>=32768 else value
                stored=value^0xA5A5;after=(pair&~mask)|(stored<<(72-pos-16))
                cases.append(dict(name=name,size=size,start=pos,volatile=vol,value=value,signed=signed,stored=stored,before=[pair>>36,pair&WORD],after=[after>>36,after&WORD]))
    s+=['int main(void) {']
    for i,c in enumerate(cases,1):
        a,b=c['before'];x,y=c['after'];n=c['name']
        s+=[' fail_id=%d; WORD0=%s; WORD1=%s; GUARD=0123456701234UL;'%(i,lit(a),lit(b)),
            ' if (ls_%s()!=%d || lu_%s()!=%dU) return 1;'%(n,c['signed'],n,c['value']),
            ' if (WORD0!=%s || WORD1!=%s || GUARD!=0123456701234UL) return 1;'%(lit(a),lit(b)),
            ' st_%s(%dU);'%(n,c['stored']),
            ' if (WORD0!=%s || WORD1!=%s || GUARD!=0123456701234UL) return 1;'%(lit(x),lit(y))]
    s+=[' fail_id=0; return 0; }']
    return '\n'.join(s)+'\n',cases

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    ap.add_argument('--expect-defect',action='store_true')
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gcc=p/'bin/pdp10-dec-none-gcc'
    require(sha(cc)==a.cc1_sha256,'compiler')
    require(not a.expect_defect or sha(cc)==CCBASE,'baseline')
    anchor=ROOT/'manifests/PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json'
    require(sha(anchor)=='fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f','parent')
    for f,h in json.loads(anchor.read_text())['installed_files'].items():
        if f.endswith('.a'):require(sha(p/f)==h,'archive '+f)
    anchor=ROOT/'manifests/PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json'
    require(sha(anchor)=='b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042','tool parent')
    for f,h in json.loads(anchor.read_text())['tool_sha256'].items():
        if f not in ('kcc','pdp10-dec-none-gcc'):require(sha(p/'bin'/f)==h,'tool '+f)
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    require(Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc.resolve(),'selector')
    src,cases=source()
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def task(j):
        arch,bits,opt=j;name='%s-%d-%s'%j;d=w/name;d.mkdir()
        (d/'oracle.c').write_text(src)
        r=dict(cell=name,source_sha256=sha(d/'oracle.c'),status='FAIL',models={})
        try:
            flags=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-ffreestanding']
            with (d/'compile.log').open('wb') as f:subprocess.run([gcc,*flags,'-S','oracle.c','-o','oracle.s'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            r['assembly_sha256']=sha(d/'oracle.s')
            asm=(d/'oracle.s').read_text()
            with (d/'assemble.log').open('wb') as f:
                proc=subprocess.run([p/'bin/das','-F','-C','-o','oracle.dobj','oracle.s'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=60)
            r['assemble_rc']=proc.returncode;r['assemble_log_sha256']=sha(d/'assemble.log')
            if a.expect_defect:
                require(proc.returncode!=0 and 'TOOBIG' in asm and 'TOOBIG' in (d/'assemble.log').read_text(),'exact defect')
                r['status']='EXPECTED_DEFECT'
            else:
                require(proc.returncode==0 and 'TOOBIG' not in asm,'assembly')
                r['object_sha256']=sha(d/'oracle.dobj')
                for model in ('aap','simh'):
                    cmd=[p/'bin/p10run','--machine','pdp6','--emulator',model,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','45','--workdir',d/model,'--name','exact16-v529','--expect','__test_exit=0','--expect','fail_id=0','--gcc-extra',flags[0],'--gcc-extra',flags[1],support[0],d/'oracle.s',*support[1:]]
                    proc=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=75)
                    log=d/(model+'.log');log.write_text(proc.stdout)
                    rep=d/model/'exact16-v529.report.txt'
                    r['models'][model]=dict(status='PASS' if proc.returncode==0 else 'FAIL',log_sha256=sha(log),report_sha256=sha(rep) if rep.exists() else None)
                require(all(x['status']=='PASS' for x in r['models'].values()),'model result')
                r['status']='PASS'
        except Exception as e:r['error']=str(e)
        print(name,r['status'],r.get('error',''),flush=True);return r
    jobs=list(itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    require(sha(cc)==a.cc1_sha256,'compiler drift')
    counts=Counter(r['status'] for r in rows)
    report=dict(schema='gcc-pdp6-absolute-exact16-v529',compiler_sha256=sha(cc),script_sha256=sha(__file__),cases=cases,rows=rows,counts=dict(counts),model_runs=sum(len(r['models']) for r in rows),positive_vectors=sum(len(cases)*2 for r in rows if r['status']=='PASS'),full_context_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',dict(counts),report['model_runs'],report['positive_vectors'],flush=True)
    require(counts=={('EXPECTED_DEFECT' if a.expect_defect else 'PASS'):len(jobs)},'review required')
if __name__=='__main__':main()
