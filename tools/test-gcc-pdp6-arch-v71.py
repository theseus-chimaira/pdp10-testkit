#!/usr/bin/env python3
"""PDP-6 architecture selection and D-compatible ABI qualification.

The selected compiler is a private staged prefix. Compare all spellings
with a canonical driver invocation, verify CPP and actual cc1 assembly,
and link mixed base/native translation units without changing the DF ABI.
No native DF helper selection is expected before Task F5/F6.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARCHES = ('BASE','PDP10','166','KA10','KI10','KS10','KL10','XKL1','XKL2')
PROBE = r'''#include <float.h>
#include <stddef.h>
#include <limits.h>
struct layout { char c; double d; char tail; };
typedef char check_size[(sizeof(double)==8 && sizeof(float)==4) ? 1 : -1];
typedef char check_align[(__alignof__(double)==4 && offsetof(struct layout,d)==4 && sizeof(struct layout)==16) ? 1 : -1];
typedef char check_prec[(DBL_MANT_DIG==62 && FLT_MANT_DIG==27 && CHAR_BIT==9) ? 1 : -1];
volatile double values[] = {1.0, -1.0, 0.5, 1.0000000000000000004336808689942017736};
long long diff(long long a,long long b) { return a-b; }
int quotient(int a,int b) { return a/b; }
double arith(double a,double b) { return a*b; }
double pass(double a) { return a; }
'''
CALLEE = r'''#include <stdarg.h>
typedef union { double d; unsigned int w[2]; } Pair;
struct layout { char c; double d; char tail; };
volatile Pair saved;
double forward_pair(double a, double b) { saved.d=b; return a; }
double field(const struct layout *p) { return p->d; }
double variadic(int tag, ...) {
    va_list ap; double a,b; int marker;
    va_start(ap,tag); a=va_arg(ap,double); marker=va_arg(ap,int); b=va_arg(ap,double); va_end(ap);
    if (tag!=17 || marker!=29) return 0.0;
    saved.d=b; return a;
}
'''
CALLER = r'''typedef union { double d; unsigned int w[2]; } Pair;
struct layout { char c; double d; char tail; };
extern volatile Pair saved;
extern double forward_pair(double,double);
extern double field(const struct layout *);
extern double variadic(int,...);
volatile unsigned fail_id;
static volatile Pair a,b;
static struct layout item;
static int same(double d,unsigned int h,unsigned int l) {
    Pair p; p.d=d; return p.w[0]==h && p.w[1]==l;
}
int main(void) {
    a.w[0]=0201400000000U; a.w[1]=1U;
    b.w[0]=0576377777777U; b.w[1]=0777777777777U;
    fail_id=1; if(!same(forward_pair(a.d,b.d),a.w[0],a.w[1])) return 1;
    fail_id=2; if(saved.w[0]!=b.w[0] || saved.w[1]!=b.w[1]) return 2;
    item.c=13; item.d=b.d; item.tail=7;
    fail_id=3; if(!same(field(&item),b.w[0],b.w[1]) || item.c!=13 || item.tail!=7) return 3;
    fail_id=4; if(!same(variadic(17,a.d,29,b.d),a.w[0],a.w[1])) return 4;
    fail_id=5; if(saved.w[0]!=b.w[0] || saved.w[1]!=b.w[1]) return 5;
    fail_id=0; return 0;
}
'''


def cases():
    # (input switches, expected resolved architecture, expected explicit tuning)
    yield (), 'base', None
    for a,spellings in [('166',('166','pdp6','PDP-6','PdP6')),('base',('base','BASE')),
                        ('pdp10',('pdp10','PDP-10')),('ka10',('ka10','KA','KA-10')),
                        ('ki10',('ki10','ki','KI-10')),('ks10',('ks10','KS','KS-10')),
                        ('kl10',('kl10','kl','KL-10')),('sc20',('sc20','SC-20')),
                        ('sc25',('sc25','SC-25')),('sc30m',('sc30m','SC-30')),
                        ('sc40',('sc40','SC-40')),('xkl1',('xkl1','XKL-1')),('xkl2',('xkl2','XKL-2'))]:
        for name in spellings:
            yield ('-march='+name,),a,None
            yield ('-mcpu='+name,),a,a
    for name in ('pdp6','166','PDP-6','KA-10','ki10'):
        t={'pdp6':'166','166':'166','PDP-6':'166','KA-10':'ka10','ki10':'ki10'}[name]
        yield ('-mtune='+name,), 'base',t
    for options,a,t in [
        (('-mcpu=ka10','-march=PDP-6'),'166','ka10'),
        (('-march=PDP-6','-mcpu=ka10'),'166','ka10'),
        (('-mcpu=pdp6','-march=base'),'base','166'),
        (('-mcpu=pdp6','-mtune=ki10'),'166','ki10'),
        (('-mtune=ki10','-mcpu=pdp6'),'166','ki10'),
        (('-march=ka10','-march=PDP-6'),'166',None),
        (('-march=pdp6','-march=BASE'),'base',None),
        (('-mcpu=kl10','-mcpu=PDP-6'),'166','166'),
        (('-mtune=ka10','-mtune=PDP-6'),'base','166'),
        (('-march=invalid','-march=pdp6'),'166',None),
        (('-mcpu=pdp6','-march=ki10','-mtune=ka10'),'ki10','ka10')]:
        yield options,a,t


def run(cmd,env,log=None,ok=True):
    p=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=60)
    if log is not None:
        log.write_text(p.stdout+p.stderr,encoding='utf-8')
    assert (p.returncode==0)==ok,(cmd,p.returncode,p.stdout,p.stderr)
    return p


def macros(text):
    return {m for m in ARCHES if re.search(r'^#define __PDP10_'+m+r'__ 1$',text,re.M)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--baseline',type=Path,help='optional unmodified v59 prefix for canonical controls')
    ap.add_argument('--selection-only',action='store_true')
    ap.add_argument('--machine',choices=('pdp6','ka10'),default='pdp6',
                    help='run the existing mixed-architecture ABI fixture on this CPU')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve(); gcc=prefix/'bin/pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-arch-v71.',dir=tmp)); print('Evidence:',work,flush=True)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'): env.pop(key,None)
    src=work/'probe-v71.c';src.write_text(PROBE,encoding='ascii')
    results=0; base_checks=0
    for bits in (71,72):
        abi='-mlong-long-%dbit'%bits
        for i,(opts,a,t) in enumerate(cases()):
            directory=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
            if a=='166':directory=directory/'pdp6'
            if bits==72:directory=directory/'raw72'
            expected_lib=directory/'libgcc.a';assert expected_lib.is_file()
            canonical=('-march='+a,)+(('-mtune='+t,) if t else ())
            want='KL10' if a.startswith('sc') else a.upper()
            actual=run([gcc,abi,*opts,'-dM','-E',src],env).stdout
            assert macros(actual)=={want},(opts,macros(actual),want)
            assert re.search(r'^#define __LONG_LONG_%dBIT__ 1$'%bits,actual,re.M)
            assert re.search(r'^#define DBL_MANT_DIG 62$',actual,re.M)
            assert not re.search(r'^#define __LONG_LONG_%dBIT__'% (72 if bits==71 else 71),actual,re.M)
            f=work/('%d-%03d-v71.s'%(bits,i)); ref=work/('%d-%03d-ref-v71.s'%(bits,i))
            run([gcc,abi,*opts,'-O2','-S',src,'-o',f],env)
            run([gcc,abi,*canonical,'-O2','-S',src,'-o',ref],env)
            assert f.read_bytes()==ref.read_bytes(),(opts,canonical)
            assert Path(run([gcc,abi,*opts,'-print-libgcc-file-name'],env).stdout.strip()).samefile(expected_lib)
            if args.baseline:
                before=work/('%d-%03d-before-v71.s'%(bits,i)); old=args.baseline/'bin/pdp10-dec-none-gcc'
                # Avoid the old -mcpu precedence bug by invoking only canonical
                # independent options. The old code generation is the control.
                run([old,abi,*canonical,'-O2','-S',src,'-o',before],env)
                assert f.read_bytes()==before.read_bytes(),(opts,canonical,'baseline assembly changed')
                base_checks+=1
            results+=1
    print('Selection cases:',results,'baseline exact assembly controls:',base_checks,flush=True)
    cc1=Path(run([gcc,'-print-prog-name=cc1'],env).stdout.strip()); assert cc1.samefile(prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')
    failures=0
    reject=work/'reject-v71.c'; reject.write_text('int f(void) { return 0; }\n')
    for opts in (('-march=badcpu',),('-mtune=badcpu',),('-mcpu=badcpu',),('-march=',),('-mpdp6-float',),('-mno-pdp6-float',),('-march=pdp6','-mgfloat'),('-mcpu=PDP-6','-mgfloat','-mdfloat')):
        for phase in ('-E','-S'):
            p=run([gcc,*opts,phase,reject,'-o',work/'reject-v71.out'],env,ok=False)
            assert 'unknown CPU' in p.stderr or 'obsolete' in p.stderr or 'incompatible' in p.stderr, p.stderr
            failures+=1
        # Direct cc1 must also reject the obsolete flag, incompatible
        # G-format and unknown effective CPU, independent of the driver.
        p=run([cc1,'-quiet',*opts,reject,'-o',work/'reject-cc1-v71.s'],env,ok=False)
        assert 'unknown CPU' in p.stderr or 'unrecognized' in p.stderr or 'invalid option' in p.stderr or 'incompatible' in p.stderr, p.stderr
        failures+=1
    for opts in (('-march=base','-mgfloat'),('-march=kl10','-mgfloat'),('-mtune=pdp6','-mgfloat')):
        output=run([gcc,*opts,'-dM','-E',src],env).stdout
        assert '#define __PDP10_GFLOAT__ 1' in output
    print('Rejected option/phase combinations:',failures,flush=True)
    if args.selection_only:
        return 0
    caller=work/'caller-v71.c';callee=work/'callee-v71.c';caller.write_text(CALLER);callee.write_text(CALLEE)
    count=0
    pairs = (('base','pdp6'),('pdp6','base')) if args.machine == 'pdp6' else (('base','ka10'),('ka10','base'),('ka10','ka10'))
    backends = ('aap','simh') if args.machine == 'pdp6' else ('simh',)
    for bits in (71,72):
        abi='-mlong-long-%dbit'%bits
        for opt in ('O0','O1','O2','Os'):
            for a,b in pairs:
                sub=work/('%d-%s-%s-%s'%(bits,opt,a,b));sub.mkdir()
                for name,arch,source in (('caller',a,caller),('callee',b,callee)):
                    run([gcc,abi,'-march='+arch,'-'+opt,'-S',source,'-o',sub/(name+'.s')],env)
                images=[]
                for backend in backends:
                    out=sub/backend
                    run([prefix/'bin/p10run','--machine',args.machine,'--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','100000','--timeout','40','--gcc-extra',abi,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',sub/'caller.s',sub/'callee.s'],env,sub/(backend+'.log'))
                    report=(out/'guest.report.txt').read_text();assert 'result=PASS' in report and ('termination=HALT' in report if backend=='aap' else 'HALT instruction, PC: 000000' in report)
                    images.append((out/'guest.dxr').read_bytes());count+=1
                assert all(image == images[0] for image in images)
    print('Mixed base/'+args.machine+' DF ABI:',count,'guest configurations PASS',flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
