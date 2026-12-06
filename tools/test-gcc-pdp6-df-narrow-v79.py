#!/usr/bin/env python3
"""Independent exact DF -> SF / SF -> DF regression through compiled C.

Normalized finite values, both continuation sign states, nearest-even
narrowing; range overflow saturates
as in GCC literal conversion. Check raw words, not floating comparison.
Separate translation units prevent folding the runtime conversion away.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('const_v74', Path(__file__).with_name('test-gcc-pdp6-constants-v74.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def cases():
    rng = random.Random(16679)
    rows = set()
    for e in (-128, -127, -63, -1, 0, 1, 2, 63, 126, 127):
        for hi in (1<<26, (1<<26)+1, (1<<26)+2, (1<<27)-2, (1<<27)-1):
            for lo in (0, 1, (1<<34)-1, 1<<34, (1<<34)+1, (1<<35)-1):
                for sign in (-1, 1):
                    rows.add(sign*((hi<<35)|lo)*m.power(e-62))
    for _ in range(256):
        rows.add(rng.choice((-1,1))*rng.randrange(1<<61,1<<62)*m.power(rng.randrange(-128,128)-62))
    rows.add(m.Fraction(0))
    for x in sorted(rows):
        df = m.encode(x, 62)
        sf = m.encode(x, 27)
        if sf is None:
            # The only excluded ideal result here is exponent 256 after
            # rounding, for which the compiler's conversion saturates.
            sf = m.encode((-1 if x<0 else 1)*((1<<27)-1)*m.power(127-27),27)
        assert df is not None and sf is not None
        yield df+sf+m.encode(m.decode(sf,27),62)


def df_literal(hi, lo):
    n=(hi<<35)|(lo&((1<<35)-1))
    if n==0:return '0.0'
    sign=-1 if hi&m.B else 1
    mag=(sign*n)%(1<<71)
    return m.literal(mag&((1<<62)-1),(mag>>62)-128,62,sign)


def source(rows):
    c=['typedef union { double d; unsigned int w[2]; } D;',
       'typedef union { float f; unsigned int w; } S;',
       'extern float narrow(double); extern double widen(float);',
       'volatile unsigned int fail_id,observed_hi,observed_lo,expected_hi,expected_lo;',
       'static const unsigned int rows[][5]={']
    c+=['{'+','.join('0%012oU'%x for x in r)+'},' for r in rows]
    c+=['};','static volatile const float folded[]={'+','.join('(float)('+df_literal(r[0],r[1])+')' for r in rows)+'};',
        'static volatile D input; static volatile S scalar;',
        'int main(void) { unsigned i; D d; S s;',
        'for(i=0;i<sizeof(rows)/sizeof(rows[0]);++i) {',
        'input.w[0]=rows[i][0]; input.w[1]=rows[i][1];',
        'fail_id=2*i+1; s.f=narrow(input.d); observed_hi=s.w; expected_hi=rows[i][2];',
        'if(s.w!=expected_hi) return 1;',
        's.f=folded[i]; observed_hi=s.w; if(s.w!=expected_hi) return 3;',
        'scalar.w=rows[i][2]; fail_id=2*i+2; d.d=widen(scalar.f);',
        'observed_hi=d.w[0]; observed_lo=d.w[1]; expected_hi=rows[i][3]; expected_lo=rows[i][4];',
        'if(d.w[0]!=expected_hi || d.w[1]!=expected_lo) return 2;',
        '} fail_id=0; return 0; }']
    return '\n'.join(c)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--arch',choices=('pdp6','base','ka10','ki10'),default='pdp6')
    ap.add_argument('--jobs',type=int,default=6)
    ap.add_argument('--direct',action='store_true',help='check direct helper ABI and independent link replay')
    ap.add_argument('--baseline',action='store_true',help='require a narrowing failure in every configuration')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve(); gcc=prefix/'bin/pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-df-narrow-v79.',dir=tmp)); print('Evidence:',work,flush=True)
    rows=list(cases())
    if not args.baseline:
        # The redundant continuation sign is not part of the fraction.
        # In particular, a later hardware result may clear that bit.
        rows += [(r[0],r[1] ^ (1<<35))+r[2:] for r in rows]
    print('Cases:',len(rows),flush=True)
    if args.direct:
        assert not args.baseline
        common=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
        audit=common['audit'];symbol='__truncdfsf2'
        tasks=[(bits,start,rows[start:start+128]) for bits in (71,72) for start in range(0,len(rows),128)]
        def direct(task):
            bits,start,batch=task;sub=work/('%d-%04d'%(bits,start));sub.mkdir()
            src=sub/'direct-v79.s';src.write_text(common['assembly'](symbol,[(r[:2],r[2:3]) for r in batch]),encoding='ascii')
            abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(prefix));lib=Path(subprocess.check_output([gcc,'-march='+args.arch,abi,'-print-libgcc-file-name'],env=env,text=True).strip())
            archive=audit.archive(lib);images=[]
            for backend in ('aap','simh'):
                out=sub/backend;p=subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','40','--gcc-extra',abi,'--gcc-extra','-march='+args.arch,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src],env=env,capture_output=True,text=True,timeout=60)
                (sub/(backend+'.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,(sub,p.stderr)
                roots=[audit.object_data(audit.words(f)) for f in sorted(out.glob('p10run-*.dobj'))]
                objs,selected,defs=audit.resolve(roots,{'libgcc':archive})
                assert selected==[('libgcc',archive['index'][symbol])],selected
                tw,dw,bw,addr,image=audit.replay_image(objs,defs,0o1000)
                actual={name:int(a,8) for name,a in (line.split() for line in (out/'guest.map').read_text().splitlines())}
                w=audit.words(out/'guest.dxr');assert actual==addr and w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image
                assert audit.replay_entry(objs,addr,0o1000,tw+dw)==0o1000
                images.append(w)
            assert images[0]==images[1]
            return 2*len(batch)
        with ThreadPoolExecutor(max_workers=args.jobs) as ex: results=list(ex.map(direct,tasks))
        print('Direct helper calls, ABI preservation and link replay:',sum(results),'PASS',flush=True)
        return 0
    tasks=[]; machine='pdp6' if args.arch in ('pdp6','base') else args.arch
    backends=('aap','simh') if machine=='pdp6' else ('simh',)
    for start in range(0,len(rows),128):
        if args.baseline and start:break
        batch=rows[start:start+128]; sub=work/('%04d'%start);sub.mkdir()
        (sub/'case-v79.c').write_text(source(batch),encoding='ascii')
        (sub/'op-v79.c').write_text('float narrow(double d) { return (float)d; }\ndouble widen(float f) { return (double)f; }\n',encoding='ascii')
        for bits in (71,72):
            for opt in ('0','1','2','s'):
                tasks.append((sub,len(batch),bits,opt))
    def run(task):
        base,n,bits,opt=task; sub=base/('%d-O%s'%(bits,opt));sub.mkdir();abi='-mlong-long-%dbit'%bits;asms=[]
        env=dict(os.environ,PDP10_PREFIX=str(prefix))
        for stem in ('case','op'):
            asm=sub/(stem+'-v79.s');p=subprocess.run([gcc,'-std=gnu99','-march='+args.arch,abi,'-O'+opt,'-S',base/(stem+'-v79.c'),'-o',asm],env=env,capture_output=True,text=True,timeout=60)
            (sub/(stem+'-compile.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,(sub,p.stderr);asms.append(asm)
        if not args.baseline:
            assert '__truncdfsf2' in asms[1].read_text(), 'missing rounding helper call'
        images=[]
        for backend in backends:
            out=sub/backend;p=subprocess.run([prefix/'bin/p10run','--machine',machine,'--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','40','--gcc-extra',abi,'--gcc-extra','-march='+args.arch,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0','--examine','observed_hi','--examine','observed_lo','--examine','expected_hi','--examine','expected_lo',ROOT/'support/crt0-upstream-v1.s',*asms],env=env,capture_output=True,text=True,timeout=60)
            (sub/(backend+'.log')).write_text(p.stdout+p.stderr)
            report=(out/'guest.report.txt').read_text()
            if args.baseline:
                # Verify this is a genuine guest narrowing error, not a
                # compiler, linker, emulator, or timeout failure.
                assert p.returncode and 'result=FAIL' in report and re.search(r'__test_exit: got 000000000001',p.stderr+p.stdout),(sub,report)
            elif p.returncode or 'result=PASS\n' not in report:
                print('FAIL',sub,backend,p.stderr,flush=True);return 0
            if not args.baseline:
                assert re.search(r'^__truncdfsf2\s+[0-7]+$',(out/'guest.map').read_text(),re.M)
                lib=Path(subprocess.check_output([gcc,'-march='+args.arch,abi,'-print-libgcc-file-name'],env=env,text=True).strip())
                archive=m.audit.archive(lib)
                member=archive['members'][archive['index']['__truncdfsf2']]
                assert member['integer_abi']==bits and member['text']
                assert not any(k==2 for _,k,_,_ in member['symbols'])
                assert not member['data'] and not member['bss']
            images.append((out/'guest.dxr').read_bytes())
        assert all(x==images[0] for x in images)
        return len(backends)
    with ThreadPoolExecutor(max_workers=args.jobs) as ex: results=list(ex.map(run,tasks))
    print('Guest configurations:',sum(results),'/',len(tasks)*len(backends),'expected failures' if args.baseline else 'PASS',flush=True)
    return int(not all(results))


if __name__=='__main__':raise SystemExit(main())
