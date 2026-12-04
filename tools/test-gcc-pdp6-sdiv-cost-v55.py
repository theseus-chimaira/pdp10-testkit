#!/usr/bin/env python3
"""Task A: exercise the actual signed SI DIV/MOD cost hook and guest lowering.

GDB is used only for host RTL probes; the guest tests use ordinary compiler
output and independent integer results. An optional baseline cc1 checks
that this cost-equivalent refactor does not alter generated assembly.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Nominal v2/v3/v7 model constants, rounded up in units of MOVE/4.
REGISTER = 3*4351 + 7275 + 4831 + 5700 + 9831 + 43520
LOAD = 8471


def units(ticks):
    return (ticks*4+4350)//4351


def hook_probe(cc1, work, arch, opt, bits):
    work.mkdir()
    src = work/'probe-v55.c'
    src.write_text('int q(int a,int b) { return a/b; }\n', encoding='ascii')
    flags = '-march=%s -mtune=166 -%s -mlong-long-%dbit' % (arch,opt,bits)
    code = '''set pagination off
set confirm off
break pdp10_speed_cost_v6
run -quiet %s probe-v55.c -o probe-v55.s
disable 1
set $a = gen_rtx_REG(SImode, 2)
set $b = gen_rtx_REG(SImode, 3)
set $c = gen_rtx_REG(SImode, 4)
set $addr = gen_rtx_CONST_INT(VOIDmode, 1024)
set $one = gen_rtx_CONST_INT(VOIDmode, 1)
set $zero = gen_rtx_CONST_INT(VOIDmode, 0)
set $two = gen_rtx_CONST_INT(VOIDmode, 2)
set $neg = gen_rtx_CONST_INT(VOIDmode, -2)
set $m = gen_rtx_MEM(SImode, $addr)
call set_mem_align($m,36)
set $idx = gen_rtx_fmt_ee(PLUS,SImode,$c,$one)
set $mi = gen_rtx_MEM(SImode,$idx)
call set_mem_align($mi,36)
set $mr = gen_rtx_MEM(SImode,$c)
call set_mem_align($mr,36)
set $mind = gen_rtx_MEM(SImode,$mr)
call set_mem_align($mind,36)
set $mbad = gen_rtx_MEM(SImode,$addr)
call set_mem_align($mbad,18)
''' % flags
    setup = 3*4351 + 7275
    prices = {'b': units(REGISTER), 'm': units(REGISTER+LOAD),
              'mi': units(REGISTER+LOAD), 'mr': units(REGISTER+LOAD),
              'mind': units(REGISTER+LOAD+4700), 'mbad': -1,
              'one': units(2*4351+4831), 'two': units(setup+43520+9451),
              'neg': units(setup+43520+12991), 'zero': -1, 'nonreg': -1}
    want = {}
    for op in ('DIV','MOD'):
        for form, value in prices.items():
            args = '$one,$m' if form == 'nonreg' else '$a,$'+form
            code += ('printf "CASE %s %s %%d\\n", pdp10_speed_cost_v6('
                     'gen_rtx_fmt_ee(%s,SImode,%s),SET)\n') % (op,form,op,args)
            want[(op,form)] = value if arch in ('166','base') and opt!='Os' else -1
    cmdfile = work/'probe-v55.gdb'
    cmdfile.write_text(code+'quit\n', encoding='ascii')
    p = subprocess.run(['gdb','-nx','-batch','-x',cmdfile,cc1], cwd=work,
                       capture_output=True,text=True,timeout=60)
    (work/'gdb-v55.log').write_text(p.stdout+p.stderr)
    rows = re.findall(r'^CASE (DIV|MOD) (\w+) (-?\d+)$',p.stdout,re.M)
    assert p.returncode==0 and len(rows)==len(want),(work,p.stdout,p.stderr)
    assert {(a,b):int(c) for a,b,c in rows}==want,(work,rows,want)
    return len(rows)


def guest_source(path):
    text = '''static volatile int divisor, table[4];
static volatile int result;
#define NI __attribute__((noinline))
static int NI qreg(int a,int b) { return a/b; }
static int NI rreg(int a,int b) { return a%b; }
static int NI qmem(int a) { return a/divisor; }
static int NI rmem(int a) { return a%divisor; }
static int NI qidx(int a,volatile int *p,int i) { return a/p[i]; }
static int NI ridx(int a,volatile int *p,int i) { return a%p[i]; }
static const int cases[][4] = {\n'''
    vectors = [(a,b) for a in (-(1<<35),-(1<<35)+1,-1234567,-7,0,7,(1<<35)-1)
               for b in (-123457,-3,-2,-1,1,2,3,123457,(1<<35)-1)
               if (a,b)!=(-(1<<35),-1)]
    for a,b in vectors:
        q = abs(a)//abs(b)*(-1 if (a<0)!=(b<0) else 1)
        r = a-q*b
        # Spell the minimum as a signed expression, avoiding an unsigned
        # out-of-range positive decimal literal before unary negation.
        values = ['(-34359738367L-1L)' if v == -(1<<35) else '%dL'%v
                  for v in (a,b,q,r)]
        text += ' {'+','.join(values)+'},\n'
    text += '''};
int main(void)
{
    unsigned i; int a,b,q,r;
    for(i=0;i<sizeof(cases)/sizeof(cases[0]);++i) {
        a=cases[i][0]; b=cases[i][1]; q=cases[i][2]; r=cases[i][3];
        divisor=b; table[2]=b;
        result=qreg(a,b); if(result!=q) return 1;
        result=rreg(a,b); if(result!=r) return 2;
        result=qmem(a); if(result!=q) return 3;
        result=rmem(a); if(result!=r) return 4;
        result=qidx(a,table,2); if(result!=q) return 5;
        result=ridx(a,table,2); if(result!=r) return 6;
    }
    return 0;
}
'''
    path.write_text(text, encoding='ascii')
    return len(vectors)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cc1',type=Path)
    ap.add_argument('--baseline-cc1',type=Path)
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve()
    cc1=(args.cc1 or Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc','-print-prog-name=cc1'],text=True).strip())).resolve()
    baseline=args.baseline_cc1.resolve() if args.baseline_cc1 else None
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-sdiv-cost-v55.',dir=tmp))
    print('Evidence:',work,flush=True)
    host=0
    for name,compiler in [('candidate',cc1)]+([('baseline',baseline)] if baseline else []):
        for arch,opt,bits in [('166','O2',71),('166','O2',72),('base','O2',71),('166','Os',71),('ka10','O2',71)]:
            host+=hook_probe(compiler,work/('%s-%s-%s-%d'%(name,arch,opt,bits)),arch,opt,bits)
    print('Actual cost-hook checks:',host,flush=True)
    src=work/'signed-div-v55.c'; count=guest_source(src)
    override=work/'candidate-driver';override.mkdir();(override/'cc1').symlink_to(cc1)
    if baseline:
        old=work/'baseline-driver';old.mkdir();(old/'cc1').symlink_to(baseline)
    gcc=prefix/'bin/pdp10-dec-none-gcc';guest=compared=0
    for directory,compiler in [(override,cc1)]+([(old,baseline)] if baseline else []):
        selected=subprocess.check_output([gcc,'-B'+str(directory)+'/',
                                          '-print-prog-name=cc1'],text=True).strip()
        assert Path(selected).samefile(compiler),(selected,compiler)
    for bits in (71,72):
        for arch,opt in [('166','O0'),('166','O2'),('166','Os'),('base','O2')]:
            path=work/('guest-%s-%s-%d'%(arch,opt,bits));path.mkdir()
            asm=path/'signed-div-v55.s'
            flags=['-march='+arch,'-mtune=166','-'+opt,'-mlong-long-%dbit'%bits,'-S',src]
            subprocess.run([gcc,'-B'+str(override)+'/',*flags,'-o',asm],check=True,timeout=60)
            if baseline:
                before=path/'before-v55.s'
                subprocess.run([gcc,'-B'+str(old)+'/',*flags,'-o',before],check=True,timeout=60)
                assert before.read_bytes()==asm.read_bytes(),path
                compared+=1
            for backend in ('aap','simh'):
                rd=path/backend
                cmd=[prefix/'bin/p10run','--machine','pdp6','--emulator',backend,
                     '--mode','deposit','--exec-mode','step','--step-limit','1000000',
                     '--timeout','60','--gcc-extra','-mlong-long-%dbit'%bits,
                     '--workdir',rd,'--name','guest','--expect','__test_exit=0',
                     ROOT/'support/crt0-upstream-v1.s',asm]
                p=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
                (path/(backend+'.log')).write_text(p.stdout+p.stderr)
                assert p.returncode==0,(path,backend,p.stdout,p.stderr)
                report=(rd/'guest.report.txt').read_text()
                assert 'result=PASS\n' in report
                if backend=='aap':
                    assert 'termination=HALT\n' in report
                else:
                    assert 'HALT instruction, PC: 000000' in report
                guest+=1
            print(path.name,'AAP/SIMH PASS',flush=True)
    print('Guest configurations:',guest,'vectors each:',count,'operations per vector: 6')
    print('Baseline assembly comparisons:',compared)


if __name__=='__main__':
    main()
