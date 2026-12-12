#!/usr/bin/env python3
"""System v382 wide arithmetic replay: independent word oracles.

Test constant power-of-two quotients and remainders against host integer
arithmetic, for both signs of divisor and both integer ABIs. Also rerun
all sixteen residual-lowering profiles. The frozen v361 failures are
retained separately; no installation or pattern classification change.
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
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-lowering-residual-v372.py'))
O,C,LIB,require,run=(V[k] for k in ('O','C','LIB','require','run'))
CC='a29a058cd279d1f4922ec9b9fb6bfb11fcd248238c0552dcaebc0ed65bf6656f'
SOURCE='a4508dbc44dde4bce5e5d91dcb2fc7be15cdce6463179c1990fc58021a203a81'
PARENT='32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5'
EXPANDED='f61e06ffb9de18e176b8a55ac7d1f47983cf28558c64df1c3e9ee17a602995d5'
EXPS=(1,2,3,7,17,18,19,34,35,36,37,53,62)
WORD=(1<<36)-1


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pair(n,bits):
    n &= (1<<bits)-1
    k=bits-36;h=n>>k;l=n&((1<<k)-1)
    if bits==71 and h&(1<<35):l|=1<<35
    return h,l


def source(bits):
    """Use physical input limbs and host-computed output limbs, not C division."""
    lines=['/* Host-computed oracle, signed power-of-two division. */',
           '#define NI __attribute__((noinline))','typedef long long D;',
           'typedef union { D value; struct { unsigned long hi, lo; } word; } Pair;',
           'static volatile Pair input, output;','volatile unsigned fail_id;',
           'static unsigned long mask = 0%oUL;'%((1<<(bits-36))-1)]
    n=0
    for k in EXPS:
        for sign in (1,-1):
            tag='p' if sign==1 else 'm';d=('' if sign==1 else '-')+'(1LL << %d)'%k
            for op,kind in (('/','q'),('%','r')):lines.append('D NI %s%s%d(D x) { return x %s %s; }'%(kind,tag,k,op,d))
    lines.append('int main(void) {')
    maxv=(1<<(bits-1))-1;minv=-maxv-1
    for k in EXPS:
        for sign in (1,-1):
            d=sign*(1<<k);tag='p' if sign==1 else 'm';values=sorted({minv,minv+1,-(1<<35)-1,-(1<<35),-1234567,-abs(d)-1,-abs(d),-abs(d)+1,-1,0,1,abs(d)-1,abs(d),abs(d)+1,1234567,(1<<35)-1,1<<35,maxv})
            for x in values:
                q=abs(x)//abs(d);q=-q if (x<0)!=(d<0) else q;r=x-q*d;h,l=pair(x,bits)
                lines.append(' input.word.hi=0%oUL; input.word.lo=0%oUL;'%(h,l))
                for kind,value in (('q',q),('r',r)):
                    n+=1;h,l=pair(value,bits);lines.append(' fail_id=%d; output.value=%s%s%d(input.value); if(output.word.hi!=0%oUL || (output.word.lo & mask)!=0%oUL) return 1;'%(n,kind,tag,k,h,l&((1<<(bits-36))-1)))
    lines+=[' fail_id=0; return 0;','}']
    return '\n'.join(lines)+'\n',n


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,candidate,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir();mf=M/'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json';require(sha(mf)==PARENT,'parent');r=json.loads(mf.read_text());cw=Path(r['work']);cand=prefix;gcc=prefix/'bin/pdp10-dec-none-gcc';fixture=ROOT/'tests/semantic/regression/gcc-pdp6-lowering-residual-v373.c';require(sha(fixture)==EXPANDED,'expanded fixture');require(sha(candidate/'expmed.c')==SOURCE,'candidate source')
    system=json.loads((M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261208-V389.json').read_text())
    require(sha(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261208-V389.json')=='a68d800885255d7333e58a525cb3fcc96b991fa394c9ce9ef6a8ac37c009db49','system parent')
    def bind():
        for k,h in system['files'].items():
            if k not in ('bin/pdp10-dec-none-gcc',str(LIB/'cc1'),str(LIB/'collect2'),str(LIB/'tradcpp0')):
                require(sha(prefix/k)==h,'target file '+k)
        for k,h in system['tool_sha256'].items():
            if k!='pdp10-dec-none-gcc':require(sha(prefix/'bin'/k)==h,'tool '+k)
        require(sha(prefix/LIB/'cc1')==CC,'candidate binary')
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    driver=[gcc];require(Path(subprocess.check_output([*driver,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(prefix/LIB/'cc1').resolve(),'system compiler selection')
    crt=ROOT/'support/crt0-upstream-v1.s';abort=ROOT/'support/abort-v1.s'
    for s in (crt,abort):run([prefix/'bin/das','-B','-F','-C','-o',w/(s.stem+'.dobj'),s],w/(s.stem+'.log'),w,env)
    arcs={k.removeprefix(str(LIB)+'/'):O['archive'](prefix/k) for k in r['installed_sha256'] if k.startswith(str(LIB)+'/') and k.endswith('.a')};jobs=[(kind,bits,arch,opt) for kind in ('residual','edges') for bits in (71,72) for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]
    def task(j):
        kind,bits,arch,opt=j;name='%s-%d-%s-%s'%j;d=w/name;d.mkdir();row=dict(cell=name,status='FAIL')
        try:
            text,checks=(fixture.read_text(),0) if kind=='residual' else source(bits);src=d/'oracle.c';src.write_text(text,encoding='ascii');row.update(source_sha256=sha(src),checks=checks);args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-ffreestanding','-S','oracle.c','-o','oracle.s'];run([*driver,*args],d/'compile.log',d,env);run([prefix/'bin/das','-B','-F','-C','-o','oracle.dobj','oracle.s'],d/'assemble.log',d,env);raw='raw72/' if bits==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'];roots=[w/(crt.stem+'.dobj'),d/'oracle.dobj',w/(abort.stem+'.dobj')];run([prefix/'bin/dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[prefix/LIB/k for k in keys]],d/'link.log',d,env);addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,(),False);row.update(**link,assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'oracle.dobj'));row.update(logs=C['execute'](prefix/'bin',d,d/'guest.dxr',addr,env,False),status='PASS')
        except Exception as e:row.update(error=str(e),traceback=traceback.format_exc())
        return row
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for x in pool.map(task,jobs):rows.append(x);print(x['cell'],x['status'],x.get('checks'),x.get('error',''),flush=True)
    bind();ok=[x for x in rows if x['status']=='PASS'];out=dict(schema='gcc-pdp6-candidate-wide-signed-v440',parent_sha256=PARENT,candidate_cc1_sha256=CC,candidate_source_sha256=SOURCE,script_sha256=sha(__file__),fixture_sha256=EXPANDED,support_sha256={str(s):sha(s) for s in (crt,abort)},rows=rows,counts=dict(Counter(x['status'] for x in rows)),fresh_model_runs=2*len(ok),positive_word_checks=2*sum(x['checks'] for x in ok),classification_changed=False,full_qualification_complete=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',out['counts'],out['positive_word_checks'],flush=True)
    require(len(ok)==len(jobs),'division failures')


if __name__=='__main__':main()
