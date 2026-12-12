#!/usr/bin/env python3
"""Force the actual RTL coefficient simplification through guest compilation.

A test-only expand_mult hook substitutes the specified shift+multiply
expression for the sentinel multiplication. The simplifier, register
allocation and all target code emission are unchanged. Expected target
words are computed by independent host integer arithmetic.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def fixture(bits):
    mask=(1<<bits)-1
    low_mask=(1<<(bits-36))-1
    counts=(35,61,62,63,64,bits-2,bits-1)
    vals=(0,1,2,3,7,1<<35,1<<62,1<<63,1<<64,mask,mask-1,1<<(bits-1))
    lines=['typedef unsigned long long D;',
           'typedef union { D value; struct { unsigned long hi,lo; } word; } Pair;',
           'volatile unsigned fail_id;',
           'static volatile Pair in,out;']
    for k in counts:
        # The test-only hook expands x*3 to the exact original RTL
        # (x<<k)+(x*3). No volatile input is removed.
        lines.append('D __attribute__((noinline)) coeff_v434_%d(D x) { return x*3ULL; }'%k)
    lines.append('int main(void) {')
    n=0
    def pair(x):
        x&=mask
        h=x>>(bits-36);l=x&low_mask
        if bits==71:l|=h&(1<<35)
        return h,l
    for k in counts:
        for x in vals:
            h,l=pair(x);oh,ol=pair((x<<k)+3*x)
            n+=1
            lines.append(' in.word.hi=0%oUL; in.word.lo=0%oUL; fail_id=%d;'%(h,l,n))
            lines.append(' out.value=coeff_v434_%d(in.value); if(out.word.hi!=0%oUL || out.word.lo!=0%oUL) return 1;'%(k,oh,ol))
    lines+=[' fail_id=0; return 0;','}']
    return '\n'.join(lines)+'\n',n,counts

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('clean','work','output'):
        ap.add_argument('--'+key,type=Path,required=True)
    ap.add_argument('--version',required=True)
    ap.add_argument('--expect-defect',action='store_true')
    a=ap.parse_args();b,w=(x.resolve() for x in (a.clean,a.work));w.mkdir()
    prefix=b/('prefix-v'+a.version);build=b/('build-v'+a.version)/'gcc'
    cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';csha=sha(cc)
    assert csha==sha(build/'cc1')
    frag=ROOT/'support/gcc/phase-g-wide-coeff-dispatch-v434.inc'
    s=(b/('source-v'+a.version)/'gcc/expmed.c').read_text()
    i=s.index('  rtx const_op1 = op1;',s.index('expand_mult (mode, op0'))
    end=s.index('\n',i)
    src=w/'expmed.c';src.write_text(s[:end]+'\n'+frag.read_text()+s[end:])
    archive=build/'libbackend.a';lib=w/'libbackend.a';shutil.copyfile(archive,lib)
    cmds=[shlex.split(l) for l in (b/'build.log').read_text().replace('\\\n',' ').splitlines() if l.startswith('cc ')]
    link=next(c for c in cmds if '-o' in c and c[c.index('-o')+1]=='cc1')
    plain=list(link);plain[plain.index('-o')+1]=str(w/'plain-cc1')
    link[link.index('-o')+1]=str(w/'cc1')
    link[link.index('libbackend.a')]=str(lib)
    compile=next(x for x in cmds if '-c' in x and x[-1]=='expmed.o')
    obj=w/'expmed.o';compile=[str(src) if x.endswith('/expmed.c') else str(obj) if x=='expmed.o' else x for x in compile]
    commands=[plain,compile,['ar','r',str(lib),str(obj)],['ranlib',str(lib)],link]
    with (w/'build.log').open('wb') as f:
        for i,cmd in enumerate(commands):
            subprocess.run(cmd,cwd=build,stdout=f,stderr=subprocess.STDOUT,check=True)
            if i==0:assert sha(w/'plain-cc1')==csha
    (w/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','PDP10_PHASE_G_COEFF_V434'):
        env.pop(k,None)
    driver=prefix/'bin/pdp10-dec-none-gcc'
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(job):
        cpu,bits,opt=job;d=w/('%s-%d-%s'%job);d.mkdir()
        text,n,counts=fixture(bits)
        src=d/'oracle.c';src.write_text(text,encoding='ascii')
        flags=['-march='+cpu,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-ffreestanding','-S',src.name]
        row=dict(cpu=cpu,bits=bits,opt=opt,status='FAIL',models={},checks=n,source_sha256=sha(src))
        try:
            def compile_with(cmd,e,name):
                with (d/(name+'.log')).open('wb') as f:
                    subprocess.run([*cmd,*flags,'-o',name+'.s'],cwd=d,env=e,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
                return d/(name+'.s')
            normal=compile_with([driver],env,'normal')
            control=compile_with([driver,'-B'+str(w)+'/'],env,'control')
            assert sha(normal)==sha(control)
            forced=compile_with([driver,'-B'+str(w)+'/'],dict(env,PDP10_PHASE_G_COEFF_V434='1'),'forced')
            hits=[int(x) for x in re.findall(r'^COEFF434 (\d+) \d+$',(d/'forced.log').read_text(),re.M)]
            assert sorted(hits)==sorted(counts),(hits,counts)
            row.update(hits=hits,normal_sha256=sha(normal),forced_sha256=sha(forced))
            for model in ('aap','simh'):
                out=d/model
                cmd=[prefix/'bin/p10run','--machine','pdp6','--emulator',model,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',out,'--name','coeff-v434','--expect','__test_exit=0','--expect','fail_id=0','--gcc-extra',flags[0],'--gcc-extra',flags[1],support[0],forced,*support[1:]]
                proc=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
                log=d/(model+'.log');log.write_text(proc.stdout)
                rep=out/'coeff-v434.report.txt'
                row['models'][model]=dict(status='PASS' if proc.returncode==0 and rep.exists() and 'result=PASS' in rep.read_text() else 'FAIL',log_sha256=sha(log),report_sha256=sha(rep) if rep.exists() else None,diagnostic=proc.stdout)
            if all(x['status']=='PASS' for x in row['models'].values()):row['status']='PASS'
        except Exception as e:row['error']=str(e)
        print(job,row['status'],row.get('hits'),row.get('error',''),flush=True)
        return row
    jobs=list(itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(run,jobs))
    report=dict(schema='gcc-pdp6-wide-coeff-guest-v434',compiler_sha256=csha,observer_sha256=sha(w/'cc1'),script_sha256=sha(__file__),dispatch_sha256=sha(frag),rows=rows)
    with a.output.open('x') as out:json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    assert all(len(r['models'])==2 for r in rows)
    assert (not all(r['status']=='PASS' for r in rows))==a.expect_defect
if __name__=='__main__':main()
