#!/usr/bin/env python3
"""Check C99 inline declaration provenance, lexical constraints and GNU89."""
import os
import re
import subprocess
import tempfile
from pathlib import Path

GCC = Path(os.environ["PDP10_PREFIX"]) / "bin/pdp10-dec-none-gcc"
VALID = r'''
static int hidden = 3;
extern int unavailable(void);
inline int absent(int x) { return unavailable() + x; }
inline int block(int x) { return x; }
int block_user(void) { extern int block(int); return block(1); }
inline int plain(int x);
inline int plain(int x) { return x; }
inline int late(int x) { static int n; return hidden+x+ ++n; }
extern inline int late(int);
inline int ordinary(int x) { return x+hidden; }
int ordinary(int);
int early(int);
inline int early(int x) { return x; }
extern inline int provider(int x) { return x; }
static inline int internal(int x) { static int n; return x+ ++n; }
int use(int x) { return internal(x); }
inline int constok(int x) { static const int a[2]={1,2}; return a[x]; }
inline int promoted_sizeof(void) { return sizeof hidden; }
int promoted_sizeof(void);
'''
BAD = {
    "internal-unevaluated": (
        "static int x; inline int f(void) { return sizeof x; }",
        "identifier with internal linkage"),
    "internal-function": (
        "static int x(void); inline int f(void) { return sizeof &x; }",
        "identifier with internal linkage"),
    "static-unused": (
        "inline int f(void) { static int x; return 0; }",
        "modifiable static object"),
    "static-dead-branch": (
        "inline int f(void) { if (0) { static int x; } return 0; }",
        "modifiable static object"),
    "missing-definition": ("extern inline int f(void);", "declared but not defined"),
    "duplicate-definition": (
        "inline int f(void) { return 1; } extern inline int f(void) { return 2; }",
        "redefinition"),
    "inline-typedef": ("typedef inline int F(void);", "inline specifier is only valid"),
    "inline-pointer": ("inline int (*p)(void);", "inline specifier is only valid"),
    "inline-tag": ("inline struct S { int x; };", "inline specifier is only valid"),
    "inline-local-tag": (
        "int f(void) { inline struct S { int x; }; return 0; }",
        "inline specifier is only valid"),
}
GNU89 = r'''
inline int emitted(int x) { return x+1; }
extern inline int omitted(int x) { return x+2; }
int (*volatile p)(int) = omitted;
int use(int x) { return emitted(x); }
'''


def compile_source(work, name, source, arch, opt, dialect, syntax=False):
    path = work / (name + ".c")
    path.write_text(source, encoding="ascii")
    dest = work / (name + ".s")
    args = [str(GCC), "-std=" + dialect, "-ffreestanding", "-pedantic-errors",
            "-march=" + arch, opt, str(path)]
    args += ["-fsyntax-only"] if syntax else ["-S", "-o", str(dest)]
    proc = subprocess.run(args, text=True, capture_output=True, timeout=30)
    return proc, dest


def symbols(path):
    return set(re.findall(r"^\s*\.globl\s+([A-Za-z_][A-Za-z_0-9]*)\s*$",
                          path.read_text(), re.M))


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="gcc-c99-inline-v1.", dir=tmp) as path:
        work = Path(path)
        for arch in ("base", "pdp6", "pdp10", "ka10", "ki10", "ks10"):
            for opt in ("-O0", "-O1", "-O2", "-Os"):
                for dialect in ("iso9899:1999", "gnu99"):
                    proc, dest = compile_source(work, "valid-v1", VALID, arch, opt, dialect)
                    assert proc.returncode == 0, proc.stderr
                    names = symbols(dest)
                    assert {"late", "early", "ordinary", "provider", "promoted_sizeof"} <= names, names
                    assert not {"absent", "plain", "block", "constok", "internal"} & names, names
                    assert not re.search(r"^unavailable:|\bpushj\s+17,unavailable\b", dest.read_text(), re.M)
                    total += 1
                proc, dest = compile_source(work, "gnu89-v1", GNU89, arch, opt, "gnu89")
                assert proc.returncode == 0, proc.stderr
                assert "emitted" in symbols(dest) and "omitted" not in symbols(dest)
                total += 1
        for opt in ("-O0", "-O2"):
            for name, (source, message) in BAD.items():
                for syntax in (False, True):
                    proc, _ = compile_source(work, name + "-v1", source, "pdp6", opt,
                                             "iso9899:1999", syntax)
                    assert 0 < proc.returncode < 124 and message in proc.stderr, (name, proc.stderr)
                    assert "internal compiler error" not in proc.stderr.lower(), proc.stderr
                    total += 1
    print("%d/%d exact inline emission and constraint probes PASS" % (total, total))


if __name__ == "__main__":
    main()
