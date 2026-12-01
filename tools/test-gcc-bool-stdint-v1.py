#!/usr/bin/env python3
"""Verify C99 Boolean constraints and installed PDP-10 stdint.h."""
import os
import subprocess
import tempfile
from pathlib import Path

GCC = Path(os.environ["PDP10_PREFIX"]) / "bin/pdp10-dec-none-gcc"
ROOT = Path(__file__).resolve().parents[1]
HEADER_CONTRACT = ROOT / "tests/semantic/regression/gcc-c99-stdint-contract-v1.c"

def compile_source(work, name, source, flags, syntax=False):
    path = work / (name + "-v1.c")
    path.write_text(source.rstrip() + "\n", encoding="ascii")
    dest = work / (name + "-v1.s")
    cmd = [str(GCC), "-ffreestanding", "-march=pdp6"] + flags + [str(path)]
    cmd += ["-fsyntax-only"] if syntax else ["-S", "-o", str(dest)]
    proc = subprocess.run(cmd, text=True, capture_output=True, timeout=30)
    assert "internal compiler error" not in proc.stderr.lower(), (name, proc.stderr)
    return proc, dest

def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="gcc-bool-stdint-v1.", dir=tmp) as path:
        work = Path(path)
        fields = (
            ("width2", "struct S { _Bool b:2; };", "exceeds one bit"),
            ("typedef", "typedef _Bool B; struct S { B b:2; };", "exceeds one bit"),
            ("qualified", "typedef _Bool B; union S { const B b:2; };", "exceeds one bit"),
            ("unnamed", "struct S { _Bool :2; int i; };", "exceeds one bit"),
            ("width9", "struct S { _Bool b:9; };", "exceeds one bit"),
            ("width10", "struct S { _Bool b:10; };", "exceeds one bit"),
            ("negative", "struct S { _Bool b:-1; };", "negative width"),
            ("zero", "struct S { _Bool b:0; };", "zero width"),
        )
        for mode in (["-std=c99"], ["-std=c99","-pedantic-errors"],
                     ["-std=gnu99","-pedantic-errors"]):
            for name, source, diagnostic in fields:
                for syntax in (False, True):
                    proc, _ = compile_source(work,name,source,mode+["-O0"],syntax)
                    assert 0<proc.returncode<124 and diagnostic in proc.stderr, (name,mode,proc.stderr)
                    total+=1
        for opt in ("-O0","-O1","-O2","-Os"):
            for mode in (["-std=c99","-pedantic-errors"],["-std=gnu99"]):
                source="typedef _Bool B; struct S { B b:1; B :0; const B c:1; };"
                proc, _=compile_source(work,"valid",source,mode+[opt])
                assert proc.returncode==0 and not proc.stderr, proc.stderr
                total+=1
            for width in range(2,10):
                source="struct S { _Bool b:%d; }; int f(struct S *p) {return p->b;}"%width
                proc, _=compile_source(work,"gnu-field",source,["-std=gnu99",opt])
                assert proc.returncode==0 and not proc.stderr, proc.stderr
                total+=1
            proc,_=compile_source(work,"gnu-too-wide",fields[5][1],["-std=gnu99",opt])
            assert 0<proc.returncode<124 and "exceeds its type" in proc.stderr, proc.stderr
            total+=1
        # Diagnostic without -pedantic-errors is still required for GNU99
        # pedantic mode; the extension may continue to generate code.
        proc,_=compile_source(work,"gnu-pedwarn",fields[0][1],["-std=gnu99","-pedantic"])
        assert proc.returncode==0 and "exceeds one bit" in proc.stderr, proc.stderr
        total+=1
        source=HEADER_CONTRACT.read_text(encoding="ascii")
        for width, flags in ((71,[]),(71,["-mlong-long-71bit"]),
                             (72,["-mlong-long-72bit"]),
                             (72,["-mlong-long-71bit","-mlong-long-72bit"])):
            maxval=(1<<width)-1
            check=source+("\n#if UINTMAX_MAX != %dULL || INTMAX_MAX != %dLL\n#error wrong mode limit\n#endif\n"%(maxval,(1<<(width-1))-1))
            for opt in ("-O0","-O2"):
                proc,_=compile_source(work,"header",check,
                                      ["-std=c99","-pedantic-errors",opt]+flags)
                assert proc.returncode==0 and not proc.stderr, (width,proc.stderr)
                total+=1
        for typ in ("int8_t","uint8_t","int16_t","uint16_t","int32_t",
                    "uint32_t","int64_t","uint64_t"):
            proc,_=compile_source(work,"absent-exact", "#include <stdint.h>\nint f(void) { return sizeof("+typ+"); }\n",
                                  ["-std=c99","-pedantic-errors","-O0"])
            assert 0<proc.returncode<124 and typ in proc.stderr, (typ,proc.stderr)
            assert "No such file" not in proc.stderr and "stdint.h:" not in proc.stderr, proc.stderr
            total+=1
        proc,_=compile_source(work,"gnu89-header",
                              "#include <stdint.h>\n#if UINTMAX_MAX != 2361183241434822606847ULL\n#error wrong wide limit\n#endif\nuintmax_t n=UINTMAX_MAX;\n",
                              ["-std=gnu89","-O0"])
        assert proc.returncode==0 and not proc.stderr, proc.stderr
        total+=1
    print("%d/%d Boolean and integer header probes PASS"%(total,total))

if __name__=="__main__":
    main()
