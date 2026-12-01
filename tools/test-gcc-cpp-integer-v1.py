#!/usr/bin/env python3
"""Independent target-width arithmetic oracle for preprocessing expressions."""
import argparse
import os
import random
import subprocess
import tempfile
from pathlib import Path


def generate(width):
    mask = (1 << width) - 1
    sign = 1 << (width - 1)
    rng = random.Random(20261201 + width)
    checks = []

    def add(expr, expected):
        checks.append((expr, expected))

    def u(value):
        return "0x%xULL" % (value & mask)

    def s(value):
        if value == -sign:
            return "(-%dLL-1LL)" % (sign - 1)
        if value < 0:
            return "(-%dLL)" % -value
        return "%dLL" % value

    def quotient(a, b):
        q = abs(a) // abs(b)
        return -q if (a < 0) != (b < 0) else q

    for n in (0, 1, 2, 35, 36, 63, 64, width-2, width-1):
        bit = 1 << n
        for spelling in ("%dULL" % bit, u(bit), "0%oULL" % bit):
            add("(%s) == (1ULL << %d)" % (spelling, n), True)
        add("((1ULL << %d) >> %d) == 1" % (n, n), True)
        add("((~0ULL) >> %d) == %s" % (n, u(mask >> n)), True)
        add("(-1LL >> %d) == -1" % n, True)
        add("(%s >> %d) == %s" % (s(-sign), n, s(-sign >> n)), True)

    boundaries = [0, 1, 2, (1<<35)-1, 1<<35, (1<<36)-1,
                  (1<<63)-1, 1<<63, (1<<64)-1, 1<<64,
                  sign-1, sign, sign+1, mask-1, mask]
    pairs = [(a,b) for a in boundaries for b in boundaries]
    pairs += [(rng.getrandbits(width), rng.getrandbits(width))
              for _ in range(96)]
    for a,b in pairs:
        for op, value in (("+",a+b),("-",a-b),("*",a*b),
                          ("&",a&b),("|",a|b),("^",a^b)):
            add("(%s %s %s) == %s" % (u(a),op,u(b),u(value)), True)
        for op, expected in (("<",a<b),("<=",a<=b),(">",a>b),
                             (">=",a>=b),("==",a==b),("!=",a!=b)):
            add("%s %s %s" % (u(a),op,u(b)), expected)
        if b:
            add("(%s / %s) == %s" % (u(a),u(b),u(a//b)), True)
            add("(%s %% %s) == %s" % (u(a),u(b),u(a%b)), True)
        add("~%s == %s" % (u(a),u(~a)), True)
        add("-%s == %s" % (u(a),u(-a)), True)
        a = a-sign*2 if a >= sign else a
        b = b-sign*2 if b >= sign else b
        for op, value in (("+",a+b),("-",a-b),("*",a*b)):
            if -sign <= value < sign:
                add("(%s %s %s) == %s" % (s(a),op,s(b),s(value)), True)
        for op, expected in (("<",a<b),(">",a>b),("==",a==b)):
            add("%s %s %s" % (s(a),op,s(b)), expected)
        if b and not (a == -sign and b == -1):
            q = quotient(a,b)
            add("(%s / %s) == %s" % (s(a),s(b),s(q)), True)
            add("(%s %% %s) == %s" % (s(a),s(b),s(a-q*b)), True)
    # Force nontrivial high-word quotient and remainder, signed products
    # crossing the host word, and mixed arithmetic conversions.
    for _ in range(128):
        a = rng.getrandbits(width)
        b = rng.randrange(1,1<<rng.randrange(1,width))
        add("(%s / %s) == %s" % (u(a),u(b),u(a//b)), True)
        add("(%s %% %s) == %s" % (u(a),u(b),u(a%b)), True)
        x = rng.randrange(-(1<<35),1<<35)
        y = rng.randrange(-(1<<34),1<<34)
        add("(%s * %s) == %s" % (s(x),s(y),s(x*y)), True)
        add("(%s + %s) == %s" % (s(x),u(a),u(x+a)), True)
        add("%s < %s" % (s(x),u(a)), (x&mask)<a)
        n = rng.randrange(width)
        add("(%s << %d) == %s" % (u(a),n,u(a<<n)), True)
        add("(%s >> %d) == %s" % (u(a),n,u(a>>n)), True)
    add("LLONG_MAX == %s" % s(sign-1), True)
    add("LLONG_MIN == %s" % s(-sign), True)
    add("ULLONG_MAX == %s" % u(mask), True)
    add("ULLONG_MAX + 1U", False)
    add("~0U == ULLONG_MAX", True)
    add("-1 < 0U", False)
    add("-1 < 0x%x" % sign, False)
    add("-1 < 0x%x" % (sign-1), True)
    add("(!0U - 2) < 0", True)
    add("(1 ? -1 : 1U / 0) < 0", False)
    add("(0 ? 1U / 0 : -1) < 0", False)
    add("(1 ? -1 : !0U) < 0", True)
    add("0 && (1/0)", False)
    add("1 || (LLONG_MAX+1)", True)
    add("0 ? (1/0) : (1 ? (1ULL<<64) : (1/0))", True)
    add("1 ? (0 ? (1/0) : (1ULL<<64)) : (LLONG_MIN/-1)", True)
    add("0 && ((LLONG_MIN/-1) || (LLONG_MAX*2))", False)
    add("defined(CHAR_BIT) && !defined(UNKNOWN_V1) && CHAR_BIT == 9", True)
    add("UNKNOWN_V1", False)
    add("'A' == 65 && '\\377' == 255", True)
    add("'\\777' == 511", True)
    add("L'\\x800000000' == -34359738368LL", True)
    add("(" * 96 + "1ULL<<64" + ")" * 96, True)
    add("~0U >> 64 == %s" % u(mask>>64), True)
    lines = ["#include <limits.h>"]
    expected = []
    for i, (expr, truth) in enumerate(checks):
        lines.extend(["#if "+expr, "true_%d"%i,
                      "#else", "false_%d"%i, "#endif"])
        expected.append(("true_" if truth else "false_")+str(i))
    return "\n".join(lines)+"\n", expected


def run(cmd, source, directory, name):
    path = directory/(name+".c")
    path.write_text(source, encoding="ascii")
    result = subprocess.run(cmd+[str(path)], capture_output=True,
                            text=True, timeout=60)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-dir", type=Path)
    args = parser.parse_args()
    prefix = Path(os.environ["PDP10_PREFIX"])/"bin"
    directory = args.stage_dir or prefix
    extra = ["-B"+str(directory)+"/"] if args.stage_dir else []
    gcc = [str(directory/"pdp10-dec-none-gcc"), *extra, "-E"]
    cpp = [str(directory/"pdp10-dec-none-cpp"), *extra]
    tmp = Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="gcc-cpp-integer-v1.",dir=tmp) as path:
        work = Path(path)
        for width, flags in ((71,[]),(71,["-mlong-long-71bit"]),
                             (72,["-mlong-long-72bit"]),
                             (72,["-mlong-long-72bit","-mlong-long-71bit"])):
            source, expected = generate(width)
            for driver in (gcc,cpp):
                cmd = driver+["-std=c99","-pedantic-errors","-P"]+flags
                result = run(cmd,source,work,"oracle-v1")
                actual = result.stdout.split()
                mismatch = next(((i,x,y) for i,(x,y) in enumerate(zip(expected,actual)) if x!=y),None)
                assert result.returncode==0 and not result.stderr and actual==expected, (width,flags,driver,mismatch,result.stderr[:2000],len(actual),len(expected))
                total += len(expected)
        for width, flags in ((71,[]),(72,["-mlong-long-72bit"])):
            for driver in (gcc,cpp):
                result=run(driver+["-std=c99","-pedantic-errors","-P",
                                   "-fsigned-char"]+flags,
                           "#if '\\777' == -1\ncorrect_signed\n#endif\n",
                           work,"signed-char-v1")
                assert result.returncode==0 and not result.stderr and result.stdout.split()==["correct_signed"], (width,driver,result.stderr,result.stdout)
                total+=1
        diagnostics = (
            ("literal-range",lambda w: "%dULL" % (1<<w),"integer constant out of range"),
            ("hex-range",lambda w: "0x%xULL" % (1<<w),"integer constant out of range"),
            ("octal-range",lambda w: "0%oULL" % (1<<w),"integer constant out of range"),
            ("sum",lambda w:"LLONG_MAX+1","integer overflow"),
            ("difference",lambda w:"LLONG_MIN-1","integer overflow"),
            ("negation",lambda w:"-LLONG_MIN","integer overflow"),
            ("product",lambda w:"LLONG_MAX*2","integer overflow"),
            ("negative-product",lambda w:"LLONG_MIN*2","integer overflow"),
            ("division",lambda w:"LLONG_MIN/-1","integer overflow"),
            ("modulo",lambda w:"LLONG_MIN%-1","integer overflow"),
            ("left-shift",lambda w:"1LL<<%d"%(w-1),"integer overflow"),
            ("zero-divisor",lambda w:"1ULL/0","division by zero"),
            ("float",lambda w:"1.0","floating point numbers"),
            ("suffix",lambda w:"123LUL","invalid suffix"),
        )
        count = 0
        for width, flags in ((71,[]),(72,["-mlong-long-72bit"])):
            for name, expr, diagnostic in diagnostics:
                source="#include <limits.h>\n#if "+expr(width)+"\n#endif\n"
                for driver in (gcc,cpp):
                    result=run(driver+["-std=c99","-pedantic-errors","-P"]+flags,source,work,name+"-v1")
                    assert 0<result.returncode<124 and diagnostic in result.stderr, (name,width,driver,result.returncode,result.stderr)
                    assert "internal compiler error" not in result.stderr.lower()
                    count+=1
        for width, flags in ((71,["-mlong-long-71bit"]),
                             (72,["-mlong-long-72bit"])):
            mode = work/("mode-%d-v1.c"%width)
            mode.write_text(
                "#include <limits.h>\n"
                "#if LLONG_MAX != ((1ULL<<(%d-1))-1) || ULLONG_MAX+1U != 0\n"
                "#error inconsistent mode\n"
                "#endif\nint mode_width(void) { return %d; }\n"%(width,width),
                encoding="ascii")
            normal = work/("mode-%d-integrated-v1.s"%width)
            split = work/("mode-%d-split-v1.s"%width)
            compile_cmd=gcc[:-1]+flags+["-std=c99","-pedantic-errors","-O2","-S",mode.name]
            for output, opts in ((normal,[]),(split,["-save-temps"])):
                result=subprocess.run(compile_cmd+opts+["-o",str(output)],
                                      cwd=work,capture_output=True,text=True,timeout=60)
                assert result.returncode==0 and not result.stderr, (width,opts,result.stderr)
            assert normal.read_bytes()==split.read_bytes(), width
        print("%d exact preprocessing truth values, %d diagnostic probes and 2 driver parity pairs PASS"%(total,count))


if __name__=="__main__":
    main()
