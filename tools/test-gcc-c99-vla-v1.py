#!/usr/bin/env python3
"""Check C99 VLA prototype scope, qualifiers and exact diagnostics."""
import os
import subprocess
import tempfile
from pathlib import Path

GCC = Path(os.environ["PDP10_PREFIX"]) / "bin/pdp10-dec-none-gcc"
GOOD = r'''
struct incomplete;
typedef int *P;
typedef int *PA[2];
int f(int n, int a[const static n]);
int f(int n, int a[const *]);
int f(int n, int a[static const restrict n]) { a[0]=1; return a[0]; }
int g(int a[*][*]);
int g(int a[][3]) { return a[1][2]; }
int h(int (*p)[*]);
int h(int (*p)[3]);
int h(int (*p)[3]) { return sizeof *p; }
int nested(int (*p)(int a[*])) { return p!=0; }
int unnamed(int [const *]);
int old(a) int a[const 3]; { return a[1]; }
int object(int n, int *a) {
    P restrict p=a;
    PA restrict pa={a,a+1};
    void *restrict v=a;
    struct incomplete *restrict q=0;
    int (*restrict r)[n]=(int (*)[n]){0};
    int (*fp)(int (*)[*])=0;
    return p[0]+*pa[1]+(v==0)+(q!=0)+(r!=0)+(fp!=0);
}
'''
BAD = {
    "star-file": ("int a[*];", "[*] is only valid in a function prototype"),
    "star-local": ("int f(void) { int a[*]; return 0; }",
                   "[*] is only valid in a function prototype"),
    "star-definition": ("int f(int a[*]) { return a[0]; }",
                        "[*] is only valid in a function prototype"),
    "star-inner": ("int f(int (*p)[*]) { return 0; }",
                   "[*] is only valid in a function prototype"),
    "star-oldstyle": ("int f(a) int a[*]; { return a[0]; }",
                      "[*] is only valid in a function prototype"),
    "qual-inner": ("int f(int a[2][const 3]);",
                   "static or type qualifiers in non-parameter array declarator"),
    "qual-pointer": ("int f(int (*p)[const 3]);",
                     "static or type qualifiers in non-parameter array declarator"),
    "const-pointer": ("int f(int a[const 3]) { a++; return 0; }",
                      "read-only"),
    "static-zero": ("int f(int a[static 0]);", "zero-size array"),
    "negative-size": ("int f(int a[-1]);", "negative"),
    "vla-literal-inner": ("int f(int n) { return ((int[2][n]){{1}})[0][0]; }",
                          "variable-length array type"),
    "vla-literal-typedef": ("int f(int n) { typedef int A[n]; return ((A){1})[0]; }",
                            "variable-length array type"),
    "restrict-array": ("typedef int A[2]; A restrict a;", "invalid use of `restrict'"),
    "restrict-fn": ("typedef int F(void); F *restrict p;", "invalid use of `restrict'"),
    "inline-bound": ("static int n; inline int f(int a[n]) { return a[0]; }",
                     "identifier with internal linkage"),
    "inline-unevaluated-bound": (
        "static int n; inline int f(int a[sizeof n]) { return a[0]; }",
        "identifier with internal linkage"),
}
C89 = {
    "vla": ("int f(int n) { int a[n]; return sizeof a; }", "ISO C89 forbids variable-size array"),
    "static": ("int f(int a[static 2]);", "ISO C89 does not support"),
    "star": ("int f(int a[*]);", "ISO C89 does not support"),
}


def compile_source(work, name, source, arch, opt, dialect, syntax=False):
    path = work / (name + "-v1.c")
    path.write_text(source + "\n", encoding="ascii")
    dest = work / (name + "-v1.s")
    args = [str(GCC), "-std=" + dialect, "-ffreestanding", "-pedantic-errors",
            "-march=" + arch, opt, str(path)]
    args += ["-fsyntax-only"] if syntax else ["-S", "-o", str(dest)]
    proc = subprocess.run(args, text=True, capture_output=True, timeout=30)
    assert "internal compiler error" not in proc.stderr.lower(), (name, proc.stderr)
    return proc


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="gcc-c99-vla-v1.", dir=tmp) as path:
        work = Path(path)
        for arch in ("base", "pdp6", "ka10", "ki10", "ks10", "pdp10"):
            for opt in ("-O0", "-O1", "-O2", "-Os"):
                for dialect in ("iso9899:1999", "gnu99"):
                    proc = compile_source(work, "valid", GOOD, arch, opt, dialect)
                    assert proc.returncode == 0, proc.stderr
                    total += 1
        for opt in ("-O0", "-O2"):
            for name, (source, message) in BAD.items():
                for syntax in (False, True):
                    proc = compile_source(work, name, source, "pdp6", opt,
                                          "iso9899:1999", syntax)
                    assert 0 < proc.returncode < 124 and message in proc.stderr, (name, proc.stderr)
                    total += 1
            for name, (source, message) in C89.items():
                proc = compile_source(work, "c89-"+name, source, "pdp6", opt, "iso9899:1990")
                assert 0 < proc.returncode < 124 and message in proc.stderr, (name, proc.stderr)
                total += 1
    print("%d/%d exact C99 VLA and qualifier probes PASS" % (total, total))


if __name__ == "__main__":
    main()
