#!/usr/bin/env python3
"""Compare GCC folded and executed native SF / software DF operations.

Use F1's independently qualified Type 166 oracle for SF canonical inputs,
with the exception/flag cases explicitly excluded. DF directed midpoint
cases use exact rational rounding; run the installed shared software
runtime rather than the feasibility prototypes. All observations are raw
36-bit result words; compile the runtime operators separately to prevent
constant propagation. No emulator-specific source or result oracle.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('constants_v74',Path(__file__).with_name('test-gcc-pdp6-constants-v74.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
OPS=('+','-','*','/')
IDENTITIES=(('x+0.0f','fadr',False,0),('x-0.0f','fsbr',False,0),
    ('0.0f-x','fsbr',True,0),('x*1.0f','fmpr',False,1),
    ('x*2.0f','fmpr',False,2),('x*(-1.0f)','fmpr',False,-1),
    ('x/2.0f','fdvr',False,2),('x/(-2.0f)','fdvr',False,-2),
    ('x/1.0f','fdvr',False,1),('x*0.0f','fmpr',False,0))


def sf_literal(w):
    if not w:return '0.0f'
    sign=-1 if w&m.B else 1
    mag=(sign*w)&m.WORD
    return m.literal(mag&((1<<27)-1),(mag>>27)-128,27,sign)


def sf_cases():
    counts={'noncanonical_pairs':0,'exceptional_ops':0}
    for name,a,b in m.fam.vectors():
        if any(m.encode(m.decode((w,),27),27)!=(w,) for w in (a,b)):
            counts['noncanonical_pairs']+=1;continue
        for i,op in enumerate(OPS):
            if op=='/':h,l,flags,store=m.fam.fdv.result(a,b,True)
            else:h,l,flags=m.fam.result(('fadr','fsbr','fmpr')[i],a,b);store=True
            if flags or not store:
                counts['exceptional_ops']+=1;continue
            assert m.encode(m.decode((h,),27),27)==(h,)
            yield op,sf_literal(a),sf_literal(b),(h,)
    for p,k,expr,want in m.build_cases():
        if p==27 and k.startswith('fold'):
            a,op,b=re.fullmatch(r'\((.+)\)([+*/-])\((.+)\)',expr).groups()
            yield op,a,b,want
    print('SF exclusions:',counts,flush=True)


def df_cases():
    for p,k,expr,want in m.directed_df_cases():
        a,op,b=re.fullmatch(r'\((.+)\)([+*/-])\((.+)\)',expr).groups()
        yield op,a,b,want


def source(p,rows):
    ty='float' if p==27 else 'double';words=1 if p==27 else 2
    c=['typedef union { %s f; unsigned int w[%d]; } value;'%(ty,words),
       'volatile unsigned int fail_id,observed_hi,observed_lo,expected_hi,expected_lo;',
       'static volatile %s left[]={%s};'%(ty,','.join(a for op,a,b,w in rows)),
       'static volatile %s right[]={%s};'%(ty,','.join(b for op,a,b,w in rows)),
       'static volatile %s folded[]={%s};'%(ty,','.join('('+a+')'+op+'('+b+')' for op,a,b,w in rows)),
       'static const unsigned int expected[][ %d ]={%s};'%(words,','.join('{'+','.join('0%012oU'%x for x in w)+'}' for op,a,b,w in rows)),
       'static const unsigned int opcode[]={%s};'%(','.join(str(OPS.index(op)) for op,a,b,w in rows)),
       'extern %s operation(unsigned int,%s,%s);'%(ty,ty,ty),
       'int main(void) { unsigned int i,j; value result,constant;',
       'for(i=0;i<sizeof(opcode)/sizeof(opcode[0]);++i) {',
       'fail_id=2*i+1; constant.f=folded[i]; expected_hi=expected[i][0]; observed_hi=constant.w[0];',
       'if(constant.w[0]!=expected[i][0]) return 1;']
    if words==2:c+=['expected_lo=expected[i][1]; observed_lo=constant.w[1]; if(constant.w[1]!=expected[i][1]) return 1;']
    c+=['fail_id=2*i+2; result.f=operation(opcode[i],left[i],right[i]); observed_hi=result.w[0];',
        'if(result.w[0]!=expected[i][0]) return 2;']
    if words==2:c+=['observed_lo=result.w[1]; if(result.w[1]!=expected[i][1]) return 2;']
    c+=['} fail_id=0; return 0; }']
    op=['%s operation(unsigned int opcode,%s a,%s b) {'%(ty,ty,ty),'switch(opcode) {']
    op+=['case %d: return a%s b;'%(i,x) for i,x in enumerate(OPS)]
    op+=['} return 0; }']
    return '\n'.join(c)+'\n','\n'.join(op)+'\n'


def identity_source():
    # Use literal operands in the separate runtime TU, specifically to
    # exercise the tree/RTL identities that a generic two-variable op
    # would not reach.  Also return folded literals via actual codegen
    # (literal pools and immediate operands, not only initialized data).
    rows=[]
    for e in (-100,-1,1,100):
        for mant in (1<<26,(1<<26)+1,(1<<27)-3,(1<<27)-2,(1<<27)-1):
            for sign in (-1,1):
                x=m.literal(mant,e,27,sign);a=m.encode(sign*mant*m.power(e-27),27)[0]
                for i,(expr,op,rev,c) in enumerate(IDENTITIES):
                    b=m.encode(c,27)[0];left,right=(b,a) if rev else (a,b)
                    if op=='fdvr':h,l,flags,store=m.fam.fdv.result(left,right,True)
                    else:h,l,flags=m.fam.result(op,left,right);store=True
                    assert not flags and store
                    rows.append((i,x,expr.replace('x','('+x+')'),h))
    c=['typedef union { float f; unsigned int w; } value;',
       'volatile unsigned int fail_id,observed_hi,observed_lo,expected_hi,expected_lo;',
       'extern float operation(unsigned int,float);',
       'extern float constant(unsigned int);',
       'static volatile float input[]={'+','.join(x for i,x,expr,h in rows)+'};',
       'static const unsigned int expected[]={'+','.join('0%012oU'%h for i,x,expr,h in rows)+'};',
       'static const unsigned int opcode[]={'+','.join(str(i) for i,x,expr,h in rows)+'};',
       'int main(void) { unsigned i; value v; for(i=0;i<sizeof(opcode)/sizeof(opcode[0]);++i) {',
       'expected_hi=expected[i]; fail_id=2*i+1; v.f=constant(i); observed_hi=v.w; if(v.w!=expected[i])return 1;',
       'fail_id=2*i+2; v.f=operation(opcode[i],input[i]); observed_hi=v.w; if(v.w!=expected[i])return 2;',
       '} fail_id=0; return 0; }']
    op=['float operation(unsigned int k,float x) { switch(k) {']+['case %d: return %s;'%(i,row[0]) for i,row in enumerate(IDENTITIES)]+['} return 0; }',
       'float constant(unsigned int k) { switch(k) {']+['case %d: return %s;'%(i,expr) for i,(_,_,expr,_) in enumerate(rows)]+['} return 0; }']
    return len(rows),'\n'.join(c)+'\n','\n'.join(op)+'\n'


def pool_source():
    # Exercise constant return values independently of static data layout.
    rows=[('0.0',(0,0))]
    for e in (-128,-127,-100,-1,0,1,100,126,127):
        for mant in (1<<61,(1<<61)+1,(1<<62)-2,(1<<62)-1):
            for sign in (-1,1):
                rows.append((m.literal(mant,e,62,sign),
                             m.encode(sign*mant*m.power(e-62),62)))
    rows.extend((expr,want) for p,k,expr,want in m.directed_df_cases())
    c=['typedef union { double f; unsigned int w[2]; } value;',
       'volatile unsigned int fail_id,observed_hi,observed_lo,expected_hi,expected_lo;',
       'extern double constant(unsigned int);',
       'static const unsigned int expected[][2]={'+','.join('{'+','.join('0%012oU'%x for x in w)+'}' for expr,w in rows)+'};',
       'int main(void) { unsigned i; value v; for(i=0;i<sizeof(expected)/sizeof(expected[0]);++i) {',
       'fail_id=i+1; v.f=constant(i); observed_hi=v.w[0]; observed_lo=v.w[1]; expected_hi=expected[i][0]; expected_lo=expected[i][1];',
       'if(v.w[0]!=expected_hi || v.w[1]!=expected_lo)return 1;',
       '} fail_id=0; return 0; }']
    op=['double constant(unsigned int k) { switch(k) {']+['case %d: return %s;'%(i,expr) for i,(expr,_) in enumerate(rows)]+['} return 0; }']
    return len(rows),'\n'.join(c)+'\n','\n'.join(op)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=4);ap.add_argument('--mode',choices=('sf','df','identity','pool','both'),default='both');args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();gcc=prefix/'bin/pdp10-dec-none-gcc';tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-fold-exec-v77.',dir=tmp));print('Evidence:',work,flush=True)
    tasks=[]; totals={}
    for p,rows in ((27,list(sf_cases())),(62,list(df_cases()))):
        if args.mode not in ('both','sf' if p==27 else 'df'):continue
        totals[p]=len(rows);size=256 if p==27 else 48
        for start in range(0,len(rows),size):
            batch=rows[start:start+size];base=work/('%d-%04d'%(p,start));base.mkdir();src,operator=source(p,batch)
            (base/'case-v77.c').write_text(src,encoding='ascii');(base/'operator-v77.c').write_text(operator,encoding='ascii')
            for bits in (71,72):
                for opt in (('0','1','2','s') if p==27 else ('2',)):
                    tasks.append((p,start,len(batch),base,bits,opt))
    if args.mode in ('identity','both'):
        n,src,operator=identity_source();base=work/'identity';base.mkdir();totals['identity']=n
        (base/'case-v77.c').write_text(src,encoding='ascii');(base/'operator-v77.c').write_text(operator,encoding='ascii')
        for bits in (71,72):
            for opt in ('0','1','2','s'):
                tasks.append(('identity',0,n,base,bits,opt))
    if args.mode in ('pool','both'):
        n,src,operator=pool_source();base=work/'pool';base.mkdir();totals['pool']=n
        (base/'case-v77.c').write_text(src,encoding='ascii');(base/'operator-v77.c').write_text(operator,encoding='ascii')
        for bits in (71,72):
            for opt in ('0','1','2','s'):
                tasks.append(('pool',0,n,base,bits,opt))
    def run(task):
        p,start,n,base,bits,opt=task;sub=base/('%d-O%s'%(bits,opt));sub.mkdir();abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(prefix));asms=[]
        for name in ('case','operator'):
            asm=sub/(name+'-v77.s');cp=subprocess.run([gcc,'-std=gnu99','-march=pdp6',abi,'-O'+opt,'-S',base/(name+'-v77.c'),'-o',asm],env=env,capture_output=True,text=True,timeout=60);(sub/(name+'-compile-v77.log')).write_text(cp.stdout+cp.stderr)
            assert cp.returncode==0,(sub,cp.stderr);asms.append(asm)
        images=[]
        for backend in ('aap','simh'):
            out=sub/backend;cp=subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','40','--gcc-extra',abi,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0','--examine','observed_hi','--examine','observed_lo','--examine','expected_hi','--examine','expected_lo',ROOT/'support/crt0-upstream-v1.s',*asms],env=env,capture_output=True,text=True,timeout=60);(sub/(backend+'-v77.log')).write_text(cp.stdout+cp.stderr)
            if cp.returncode:
                print('FAIL',p,start,bits,opt,backend,sub,cp.stdout[-500:],flush=True);return (p,0,False)
            report=(out/'guest.report.txt').read_text();assert 'result=PASS\n' in report and ('termination=HALT\n' in report if backend=='aap' else 'HALT instruction, PC: 000000' in report)
            images.append((out/'guest.dxr').read_bytes())
        assert images[0]==images[1]
        return p,n*2,True
    print('Unique cases:',totals,'paired guest batches:',len(tasks),flush=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:results=list(ex.map(run,tasks))
    for p in totals:
        group=[r for r in results if r[0]==p];print('Precision',p,'paired batches',sum(ok for _,_,ok in group),'/',len(group),'executed cases',sum(n for _,n,_ in group),flush=True)
    return int(not all(ok for _,_,ok in results))


if __name__=='__main__':raise SystemExit(main())
