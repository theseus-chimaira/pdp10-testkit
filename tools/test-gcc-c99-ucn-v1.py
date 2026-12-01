#!/usr/bin/env python3
"""Check UCN lexical identity, source spelling, constraints and driver parity."""
import os
import subprocess
import tempfile
from pathlib import Path

GCC = Path(os.environ["PDP10_PREFIX"]) / "bin/pdp10-dec-none-gcc"
ROOT = Path(__file__).resolve().parents[1]
FLAGS = ["-std=c99", "-pedantic-errors", "-ffreestanding", "-march=pdp6"]
LONG = r"\u03b1" * 62 + r"\u03b2"
ALT = r"\U000003B1" * 62 + r"\U000003B2"
SOURCE = ROOT / "tests/semantic/regression/gcc-c99-ucn-execution-v1.c"

def run(work, args, expected=True):
    proc = subprocess.run([str(GCC), *args], cwd=work, text=True,
                          capture_output=True, timeout=60)
    if expected:
        assert proc.returncode == 0 and not proc.stderr, (args,proc.stderr)
    else:
        assert 0 < proc.returncode < 124, (args,proc.returncode,proc.stderr)
        assert "internal compiler error" not in proc.stderr.lower(), proc.stderr
    return proc

def source(work, name, contents):
    p = work / (name+"-v1.c")
    p.write_text(contents.rstrip()+"\n", encoding="ascii")
    return p.name

def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="gcc-c99-ucn-v1.",dir=tmp) as path:
        work = Path(path)
        # Both spellings and case variants identify the same macro.
        name = source(work,"macro",r"""
#define \u03b1 4
#define M(\u03b2) (\U000003B2 + 1)
#define STR(x) #x
#define CAT(a,b) a##b
#if !defined(\U000003B1) || \U000003B1 != 4
#error wrong macro identity
#endif
int CAT(p,\U000003B3)=M(\U000003B1);
const char *s=STR(\U000003B4);
#undef \U000003B1
#ifdef \u03b1
#error wrong undef identity
#endif
int \u03b1;
""")
        pre = run(work,FLAGS+["-E","-P",name]).stdout
        assert r'p\U000003B3' in pre and r'"\U000003B4"' in pre,pre
        assert r'int \u03b1;' in pre and "4 + 1" in pre,pre
        total += 1
        # The long internal declaration may have no body yet; DECL_EXTERNAL
        # alone does not mean external linkage.
        name=source(work,"long-internal",
            "static int "+LONG+"(int);\n"
            "static int "+ALT+"(int x) { return x+1; }\n"
            "int f(int x) { return "+LONG+"(x); }")
        for opt in ("-O0","-O1","-O2","-Os"):
            run(work,FLAGS+[opt,"-S",name,"-o","internal-v1.s"])
            asm=(work/"internal-v1.s").read_text()
            assert "\\" not in asm and "$$U" not in asm,asm
            total+=1
        # Minimum external significant escaped spelling, plus a distinct
        # UCN at its end.  Keep the exact KCC-compatible assembler key.
        ext=r"ext_\u03b1\u03b2\u03b3\u03b4"
        name=source(work,"external","int "+ext+"(int x) { return x+1; }")
        run(work,FLAGS+["-S",name,"-o","external-v1.s"])
        asm=(work/"external-v1.s").read_text()
        assert "$$Uext_$03b1$03b2$03b3$03b4" in asm,asm
        total+=1
        for opt in ("-O0","-O2"):
            name=source(work,"runtime",SOURCE.read_text(encoding="ascii"))
            run(work,FLAGS+[opt,"-S",name,"-o","normal-v1.s"])
            run(work,FLAGS+[opt,"-S","-save-temps",name,"-o","split-v1.s"])
            assert (work/"normal-v1.s").read_bytes()==(work/"split-v1.s").read_bytes()
            total+=1
        bad={
            "basic":r"int \u0041;",
            "digit":r"int \u0660x;",
            "range":r"int \u2603;",
            "surrogate":r"int \uD800;",
            "above":r"int \U00110000;",
            "short":r"int x\u123;",
            "nonhex":r"int x\u03g1;",
        }
        for tag,body in bad.items():
            name=source(work,tag,body)
            for args in (["-S","-o","bad-v1.s"],["-E","-P"],["-fsyntax-only"]):
                r=run(work,FLAGS+args+[name],False)
                assert "invalid universal character name in identifier" in r.stderr,(tag,r.stderr)
                total+=1
        name=source(work,"duplicate-formal",r"#define M(\u03b1,\U000003B1) 0" + "\nint x;")
        r=run(work,FLAGS+["-E",name],False)
        assert "duplicate macro parameter" in r.stderr,r.stderr
        total+=1
        name=source(work,"long-external","int "+LONG+"=1;")
        r=run(work,FLAGS+["-S",name,"-o","bad-v1.s"],False)
        assert "exceeds assembler name limit" in r.stderr,r.stderr
        total+=1
        name=source(work,"strict89",r"int \u03b1;")
        run(work,["-std=c89","-pedantic-errors","-S",name,"-o","bad-v1.s"],False)
        total+=1
        run(work,["-std=gnu89","-S",name,"-o","gnu89-v1.s"])
        total+=1
        r=run(work,["-std=gnu89","-pedantic-errors","-S",name,"-o","bad-v1.s"],False)
        assert "C99 extension" in r.stderr,r.stderr
        total+=1
        name=source(work,"reserved","int $$Uext_$03b1=1;")
        r=run(work,["-std=gnu99","-S",name,"-o","bad-v1.s"],False)
        assert "reserved UCN assembler prefix" in r.stderr,r.stderr
        total+=1
        name=source(work,"literal-range",r'const char *p="\U00110000";')
        r=run(work,FLAGS+["-S",name,"-o","bad-v1.s"],False)
        assert "universal-character-name out of range" in r.stderr,r.stderr
        total+=1
        # Repeated alternate spellings across macro contexts and token runs.
        name=source(work,"many",r"#define \u03b1 1"+"\n"+
                    "int x = "+"+".join([r"\U000003B1"]*300)+";")
        pre=run(work,FLAGS+["-E","-P",name]).stdout
        assert pre.count("1")==300 and "\\" not in pre,pre
        total+=1
    print("%d/%d exact UCN lexical, diagnostic and driver probes PASS"%(total,total))

if __name__=="__main__":
    main()
