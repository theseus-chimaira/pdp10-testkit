#!/usr/bin/env python3
"""Check _Pragma final rescan, file ownership, and text preprocessing.

Use COMPILER_PATH for a staged cc1; otherwise use the installed compiler.
The shared semantic and negative fixtures are separately matrix-owned.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GCC = Path(os.environ["PDP10_PREFIX"]) / "bin/pdp10-dec-none-gcc"
FLAGS = ("-std=iso9899:1999", "-pedantic-errors", "-ffreestanding",
         "-march=pdp6")


def run(work, name, source, options=("-E",)):
    path = work / name
    path.write_text(source, encoding="ascii")
    return subprocess.run([str(GCC), *FLAGS, *options, str(path)],
                          cwd=work, capture_output=True, text=True, timeout=30)


def success(result):
    assert result.returncode == 0, (result.args, result.stderr)
    return result.stdout


def reject(result, diagnostic):
    assert result.returncode > 0, (result.args, result.returncode)
    assert diagnostic in result.stderr, result.stderr
    assert not re.search(r"segmentation fault|internal (compiler )?error",
                         result.stderr, re.I), result.stderr


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gcc-pragma-v1.", dir=tmp) as path:
        work = Path(path)
        # Each substitution must execute independently; stringized or
        # discarded arguments must never invoke the directive handler.
        source = r'''#define S(x) #x
#define STR(x) S(x)
#define P _Pragma("marker")
#define DUP(x) x x
#define DROP(x)
#define A(x) x + x
#define N(x) DUP(x)
static const char text[] = STR(P);
N(P)
DROP(_Pragma(not_a_string))
int f(void) { return A(1 P) P + 3; }
int g(void) { return 1 +P+2; }
#define LP (
#define ARG "operand"
_Pragma LP ARG )
_Pragma(
"multiline"
)
_Pragma(L"wide")
_Pragma("message \"a\\\\b\\n\"")
#define CAT(a,b) a ## b
CAT(_Pra,gma)("pasted")
_Pragma("#define invented 1")
#ifdef invented
#error unexpected nested directive
#endif
#if 0
_Pragma("skipped")
#endif
_Pragma("")
#pragma ordinary
int line_value = P __LINE__;
'''
        for options in (("-E",), ("-E", "-P")):
            out = success(run(work, "rescan-v1.c", source, options))
            pragmas = [line.strip() for line in out.splitlines()
                       if line.startswith("#pragma ")]
            assert pragmas.count("#pragma marker") == 7, pragmas
            for expected in ('#pragma operand', '#pragma multiline',
                             '#pragma wide', '#pragma pasted',
                             '#pragma #define invented 1', '#pragma ordinary',
                             r'#pragma message "a\\b\n"'):
                assert pragmas.count(expected) == 1, (expected, pragmas)
            assert not any("skipped" in line for line in pragmas), pragmas
            assert r'"_Pragma(\"marker\")"' in out, out
            # The last __LINE__ must still be the original source line.
            assert re.search(r"\b%d;" % len(source.splitlines()), out), out
            # Recompile the actual text, not an edited or filtered stream.
            success(run(work, "rescan-v1.i", out,
                        ("-S", "-o", str(work / "rescan-v1.s"))))
        # Check integrated callback diagnostics as well as cpp output.
        warning_source = ('#define P _Pragma("marker")\n'
                          '#define TWICE(x) x x\n#define DROP(x)\n'
                          'TWICE(P) DROP(P)\nint x;\n')
        result = run(work, "warning-v1.c", warning_source,
                     ("-S", "-Wunknown-pragmas", "-o",
                      str(work / "warning-v1.s")))
        success(result)
        assert result.stderr.count("ignoring #pragma marker") == 2, result.stderr
        shared = ROOT / "tests/semantic/regression/kcc-c99-pragma-v66k.c"
        out = success(run(work, "shared-v1.c", shared.read_text(encoding="ascii")))
        success(run(work, "shared-v1.i", out,
                    ("-S", "-o", str(work / "shared-v1.s"))))
        # Tokens in the live replacement must survive even when the
        # pragma spelling crosses the lexer's 250-token run boundary.
        padding = " ".join(["+1"] * 300)
        long_source = ("#define P _Pragma(\"long_run\")\n"
                       "#define M(x) x+x\n"
                       "int long_value = M(0 " + padding + " P);\n")
        out = success(run(work, "long-run-v1.c", long_source))
        assert out.count("#pragma long_run") == 2, out
        success(run(work, "long-run-v1.i", out,
                    ("-S", "-o", str(work / "long-run-v1.s"))))
        # File-scoped pragmas must target the underlying include file.
        for pragma in ("#pragma once", '_Pragma("once")',
                       "#define DO(x) _Pragma(#x)\nDO(once)"):
            (work / "once-v1.h").write_text(
                pragma + "\nstruct tag_v1 { int i; };\n", encoding="ascii")
            src = ('#include "once-v1.h"\n#include "once-v1.h"\n'
                   'int main(void) { struct tag_v1 v; v.i=0; return v.i; }\n')
            out = success(run(work, "once-v1.c", src))
            assert out.count("struct tag_v1 {") == 1, out
            success(run(work, "once-v1.c", src,
                        ("-S", "-o", str(work / "once-v1.s"))))
        result = run(work, "main-once-v1.c", '_Pragma("once")\nint x;\n')
        success(result)
        assert "#pragma once in main file" in result.stderr, result.stderr
        result = run(work, "main-system-v1.c",
                     '_Pragma("GCC system_header")\nint x;\n')
        success(result)
        assert "ignored outside include file" in result.stderr, result.stderr
        (work / "system-v1.h").write_text(
            '_Pragma("GCC system_header")\nextern int x;\n', encoding="ascii")
        out = success(run(work, "system-v1.c", '#include "system-v1.h"\nint y;\n'))
        assert re.search(r'^# \d+ ".*system-v1\.h" 3(?: |$)', out, re.M), out
        # Resolve quoted dependency paths relative to the real source.
        dependency = work / "dependency-v1.h"
        dependency.write_text("\n", encoding="ascii")
        dep_src = r'_Pragma("GCC dependency \"dependency-v1.h\"")' + "\nint x;\n"
        success(run(work, "dependency-v1.c", dep_src))
        result = run(work, "missing-dependency-v1.c",
                     dep_src.replace("dependency-v1.h", "absent-v1.h"))
        success(result)
        assert "cannot find source" in result.stderr, result.stderr
        # An implemented directive must take effect, not merely disappear.
        poison = ('#define DO(x) _Pragma(#x)\n'
                  'DO(GCC poison poisoned_v1)\nint poisoned_v1;\n')
        for options in (("-E",), ("-S", "-o", str(work / "negative-v1.s"))):
            reject(run(work, "poison-v1.c", poison, options),
                   'attempt to use poisoned "poisoned_v1"')
            for bad in ('_Pragma(123)', '_Pragma("x" "y")',
                        '_Pragma "x"', '_Pragma("x"', '_Pragma()',
                        '#define P _Pragma(123)\n#define ID(x) x\nID(P)'):
                reject(run(work, "negative-v1.c", bad + "\n", options),
                       "_Pragma takes a parenthesized string literal")
        print("PASS: GCC pragma rescan, text round trip, file ownership and diagnostics")


if __name__ == "__main__":
    main()
