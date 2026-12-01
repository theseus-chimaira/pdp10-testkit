#!/usr/bin/env python3
"""Exercise the production constant evaluator at native 36/71-bit width."""
import os
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
KCC = pathlib.Path(os.environ.get("KCC_SOURCE", str(pathlib.Path.home()/"git/kcc")))
COMPILER = pathlib.Path(os.environ.get("KCC_NATIVE_TEST_CC", str(KCC/"build/kcc")))
PREFIX = pathlib.Path(os.environ["PDP10_PREFIX"])
MASK = (1 << 36) - 1
LOW = (1 << 35) - 1


def fn(source, name):
    return re.search(r"(?m)^(?:static )?(?:void|int|INT|NODE \*)\s*\n"
                     + name + r"\s*\(.*?^}", source, re.S | re.M)[0]


def octal(n):
    return "0%012oUL" % (n & MASK)


def main():
    source = pathlib.Path(os.environ.get("KCC_EVAL_SOURCE", KCC / "cceval.c")).read_text()
    current = (KCC / "cceval.c").read_text()
    wide = source[source.index("static void\ndimode_iconst_put"):
                  source.index("#else\n/*", source.index("typedef unsigned long long DIMODE_UACC"))] + "#endif\n"
    overflow = source[source.rindex("#if SYS_CSI", 0, source.index("chkovf(int")):
                      source.index("\n}", source.index("chkovf(int"))+2]
    c = ['#include "cc.h"', 'volatile int fail_id, errors;',
         'void error(char *s, ...) { (void)s; ++errors; }',
         'void int_error(char *s, ...) { (void)s; ++errors; }',
         'void int_warn(char *s, ...) { (void)s; ++errors; }',
         'TYPE *typeptr[TS_MAX]; int tgcpu = TGCPU_PDP6;',
         'INT sizetype(TYPE *t) { return t->Tsize; }',
         'int tisbytepointer(TYPE *t) { (void)t; return 0; }',
         'int tisdimode_v66y(TYPE *t) { return t && tisinteg(t) && sizetype(t)==2 && !tisfloat(t); }',
         fn(current, "dimode_iconst_words_v66z"), wide, overflow,
         source[source.index("/* Canonical target floating images."):],
         fn(source, "targetint"), fn(source, "tolong"),
         fn(source, "copyflag"), fn(source, "setlog"),
         fn(source, "dimode_narrow_word_v61g")]
    if "fold_relation_v67d(int" in source:
        c.append(fn(source, "fold_relation_v67d"))
    c.extend([fn(source, "evalbinop"), fn(source, "evalcast"),
              'static TYPE si,ui,sw,uw; static NODE a,b,e;',
              'static void init(TYPE *t,int spec,int bits,int uns) {',
              't->Tspec=spec; t->Tflag=TF_INTEG|bits|(uns?TF_UNSIGN:0); t->Tsize=(bits+35)/36; }',
              'static int castcase(TYPE *from, TYPE *to, INT val, INT hi, INT lo) {',
              'NODE *r; a.Nop=N_ICONST; a.Ntype=from; a.Nflag=0; a.Niconst=val;',
              'e.Nop=N_CAST; e.Ntype=to; e.Nflag=0; e.Ncast=CAST_IT_IT; e.Nleft=&a;',
              'r=evalcast(&e); return r!=&a || !(r->Nflag&NF_WIDE) || r->n_var1.n_int!=hi || r->Niconst!=lo; }',
              'int main(void) { NODE *r;',
              'init(&si,TS_INT,36,0); init(&ui,TS_UINT,36,1);',
              'init(&sw,TS_LONGLONG,71,0); init(&uw,TS_ULONGLONG,71,1); inttype=&si;'])
    count = 0
    for f, signed in (("si",True),("ui",False)):
        for t in ("sw","uw"):
            for v in (0,1,(1<<35)-1,1<<35,MASK):
                count += 1
                n = v-(1<<36) if signed and v&(1<<35) else v
                c.append(f'fail_id={count}; if(castcase(&{f},&{t},{octal(v)},{octal(n>>35)},{octal(n&LOW)})) return 1;')
    # Compare canonical wide halves, and test modular arithmetic without
    # depending on the host's long long representation.
    for t, signed in (("sw", True), ("uw", False)):
        for x,y in ((0,1),(1,1),(1<<35,1),((1<<70)-1,1),(-1,1),(-(1<<35),-1),(-7,3)):
            if not signed:
                x &= (1<<71)-1; y &= (1<<71)-1
            for op, value in (("Q_EQUAL", x==y),("Q_NEQ",x!=y),
                              ("Q_LESS",x<y),("Q_GREAT",x>y),
                              ("Q_LEQ",x<=y),("Q_GEQ",x>=y),
                              ("Q_ANDT",x&y),("Q_OR",x|y),("Q_XORT",x^y)):
                count += 1
                rel = isinstance(value,bool)
                c.extend([f'fail_id={count}; a.Ntype=b.Ntype=&{t}; a.Nop=b.Nop=N_ICONST;',
                          f'a.Nflag=b.Nflag=NF_WIDE; a.Niconst={octal(x&LOW)}; a.n_var1.n_int={octal(x>>35)};',
                          f'b.Niconst={octal(y&LOW)}; b.n_var1.n_int={octal(y>>35)};',
                          f'e.Nop={op}; e.Ntype=&{"si" if rel else t}; e.Nflag=0; e.Nleft=&a; e.Nright=&b;',
                          'r=evalbinop(&e);',
                          f'if(r!=&e || r->Niconst!={int(value)}) return 1;' if rel else
                          f'if(r!=&a || r->Niconst!={octal(value&LOW)} || r->n_var1.n_int!={octal(value>>35)}) return 1;'])
    # Non-overflowing word/wide arithmetic, including carry across bit
    # 35 and both arithmetic and logical right shift. Avoid undefined
    # signed overflow and overflowing signed left shifts.
    for t, bits, signed in (("si",36,True),("ui",36,False),
                             ("sw",71,True),("uw",71,False)):
        for x,y in ((17,3),(-17,3),((1<<35)-1,1),(1<<34,2),(1<<35,1)):
            if not signed:
                x &= (1<<bits)-1
            if signed and x >= 1<<(bits-1):
                continue
            q = (abs(x)//y)*(-1 if x<0 else 1)
            ops = [("Q_PLUS",x+y),("Q_MINUS",x-y),("Q_MPLY",x*y),
                   ("Q_RSHFT",x>>y),("Q_ANDT",x&y),("Q_OR",x|y),
                   ("Q_XORT",x^y),("Q_EQUAL",x==y),("Q_LESS",x<y)]
            if x>=0:
                ops.append(("Q_LSHFT",x<<y))
            if bits==36:
                ops += [("Q_DIV",q),("Q_MOD",x-q*y)]
            for op,value in ops:
                rel=isinstance(value,bool)
                # Exercise bounded result cases; the dedicated cross-sign
                # subtraction and cross-half addition below this
                # bound exercise the old spurious AR diagnostics.
                if not rel and not (-(1<<(bits-1)) <= value < (1<<(bits-1))):
                    continue
                count+=1
                wide=bits==71
                c.extend([f'fail_id={count}; a.Ntype=b.Ntype=&{t}; a.Nop=b.Nop=N_ICONST;',
                          f'a.Nflag=b.Nflag={"NF_WIDE" if wide else "0"};',
                          f'a.Niconst={octal(x&LOW if wide else x)}; a.n_var1.n_int={octal(x>>35)};',
                          f'b.Niconst={octal(y&LOW if wide else y)}; b.n_var1.n_int={octal(y>>35)};',
                          f'e.Nop={op}; e.Ntype=&{"si" if rel else t}; e.Nflag=0; e.Nleft=&a; e.Nright=&b;',
                          'r=evalbinop(&e);'])
                if rel:
                    c.append(f'if(r!=&e || r->Niconst!={int(value)}) return 1;')
                elif wide:
                    c.append(f'if(r!=&a || r->Niconst!={octal(value&LOW)} || r->n_var1.n_int!={octal(value>>35)}) return 1;')
                else:
                    c.append(f'if(r!=&a || r->Niconst!={octal(value)}) return 1;')
    c = [line.replace('fail_id=', 'if(errors) return 2; fail_id=',1)
         if line.startswith('fail_id=') else line for line in c]
    c.append('if(errors) return 2; fail_id=0; return 0; }')
    tmp = pathlib.Path(os.environ.get("TMPDIR", str(pathlib.Path.home()/"tmp")))
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="native-eval-v67d.",dir=tmp) as path:
        d=pathlib.Path(path)
        src=d/"guest.c"; src.write_text("\n".join(c)+"\n",encoding="ascii")
        for opt in ("-O","-n"):
            asm=d/("guest"+opt+".s")
            subprocess.run([str(COMPILER),"-Pgnu99","-S","-v=nostats",
                "-x=pdp6","-m=gas",opt,"-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                "-DKCC_PHASE_PARSE=1","-I"+str(KCC),"-I"+str(KCC/"self/include")+"/",
                "-H"+str(KCC/"self/include")+"/","-o",str(asm),str(src)],cwd=d,check=True)
            subprocess.run([str(PREFIX/"bin/p10run"),"--machine","pdp6","--mode","deposit",
                "--exec-mode","step","--step-limit","100000000","--timeout","60",
                "--workdir",str(d/("run"+opt)),"--name","eval",
                "--expect","__test_exit=0","--expect","fail_id=0",
                str(ROOT/"support/crt0-upstream-v1.s"),str(asm)],check=True)
            print(opt,count,"native evaluator cases passed",flush=True)


if __name__ == "__main__":
    main()
