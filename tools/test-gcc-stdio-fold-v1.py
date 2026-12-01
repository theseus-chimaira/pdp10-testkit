#!/usr/bin/env python3
"""Verify target-format diagnostics and actual standalone stdio output."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GCC = Path(os.environ["PDP10_PREFIX"]) / "bin/pdp10-dec-none-gcc"
SOURCE = "tests/semantic/regression/gcc-stdio-fold-v1.c"
EXPECTED = {
    SOURCE: ("BEGIN-FOLD-V1\nBXYword\nword!\nextra:ok\narg\nignored\n"
             "count:Z\nhighAEND-FOLD-V1\n"),
    "tests/semantic/upstream/extensions/stdio-opt-1.c":
        "\nbyehello world worldd\nhello\n\nhello\n",
    "tests/semantic/upstream/extensions/stdio-opt-2.c":
        "hello\nhello world\nhello world\n\nhh\nhello world\nhello\n\nhello\n",
    "tests/semantic/upstream/extensions/stdio-opt-3.c":
        "hello\nhello worldhello worldhello world\nhhhhello world\nhello world\n",
}


def compile_source(work, name, source, flags):
    path = work / (name + ".c")
    path.write_text(source, encoding="ascii")
    return subprocess.run(
        [str(GCC), "-S", "-O2", "-march=pdp6", *flags, str(path),
         "-o", str(work / (name + ".s"))],
        capture_output=True, text=True, timeout=30)


def diagnostics(work):
    good = r'''extern int printf(const char *, ...);
extern int scanf(const char *, ...);
extern int snprintf(char *, unsigned long, const char *, ...);
void valid(int x, char *s, char *d)
{
    printf("%d:%s:%c", x, s, 'Q');
    printf("\445%s", s);
    printf("%s"+0, s);
    printf("xx%s"+2, s);
    printf("%*.*s", 4, 2, s);
    scanf("%[\400a]", d);
    snprintf(d, 1, "%d", x);
    printf("%2$s %1$d", x, s);
}
'''
    r = compile_source(work, "valid-v1", good, ("-Wformat", "-Werror"))
    assert r.returncode == 0, r.stderr
    bad = r'''extern int printf(const char *, ...);
void bad(void)
{
    printf("%s", 1);
    printf("%d", "x");
    printf("%\543", 1);
    printf("%s");
    printf("x\0%d", 1);
    printf("%");
}
'''
    r = compile_source(work, "invalid-v1", bad, ("-Wformat",))
    assert r.returncode == 0, r.stderr
    for message in ("format argument is not a pointer", "int format, pointer arg",
                    "unknown conversion type character 0x163",
                    "too few arguments for format", "embedded",
                    "spurious trailing"):
        assert message in r.stderr, (message, r.stderr)
    r = compile_source(work, "invalid-error-v1", bad, ("-Wformat", "-Werror"))
    assert r.returncode > 0 and "unknown conversion type character 0x163" in r.stderr
    # Extra arguments are evaluated even when warnings about them are
    # explicitly disabled. No folding of writable or value-used calls.
    extra = r'''extern int printf(const char *, ...);
extern int next(void);
void extra(void) { printf("%s\n", "ok", next()); }
int used(void) { return printf("%c", 'x'); }
'''
    r = compile_source(work, "extra-v1", extra, ("-Wformat", "-Wno-format-extra-args"))
    assert r.returncode == 0, r.stderr
    asm = (work / "extra-v1.s").read_text()
    assert "next" in asm and "printf" in asm and "pushj 17,puts" not in asm, asm
    writable = 'extern int printf(const char *, ...);\nvoid f(void) { printf("hello\\n"); }\n'
    r = compile_source(work, "writable-v1", writable, ("-fwritable-strings",))
    assert r.returncode == 0, r.stderr
    asm = (work / "writable-v1.s").read_text()
    assert "printf" in asm and "pushj 17,puts" not in asm, asm
    print("GCC target-format diagnostics, extra arguments, return values and writable literals PASS")


def verify(out, full=True):
    counts = dict.fromkeys(EXPECTED, 0)
    for path in sorted((out / "cells").glob("*/status")):
        row = dict(line.split("=", 1) for line in path.read_text().splitlines()
                   if "=" in line and not line.startswith("#"))
        assert row["compiler"] == "gcc" and row["status"] == "pass", row
        source = row["test"]
        assert source in EXPECTED, row
        counts[source] += 1
        reports = list((path.parent / "run").glob("*.report.txt"))
        assert len(reports) == 1, reports
        run = reports[0].read_text().split("__P10RUN_RUN__", 1)[1]
        run = run.split("__P10RUN_AFTER_RUN__", 1)[0]
        run = run[run.index("\n", run.index("PC:")) + 1:]
        actual = run.split("\nHALT instruction", 1)[0]
        assert actual == EXPECTED[source], (source, row["profile"], actual)
    assert counts[SOURCE] == 44, counts
    for source in EXPECTED:
        if source != SOURCE:
            assert counts[source] == (4 if full else 0), counts
    print("%d/%d exact stdio transcripts PASS" % (sum(counts.values()), sum(counts.values())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-existing", type=Path)
    parser.add_argument("--diagnostics-only", action="store_true")
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gcc-stdio-fold-v1.", dir=tmp) as path:
        work = Path(path)
        diagnostics(work)
        if args.diagnostics_only:
            return
        if args.verify_existing:
            verify(args.verify_existing)
            return
        selection = work / "sources-v1.txt"
        selection.write_text("\n".join(EXPECTED) + "\n", encoding="ascii")
        out = work / "matrix-v1"
        subprocess.run([str(ROOT / "run-tests.sh"), '--emulator', 'simh', "--compiler", "gcc",
                        "--source-file", str(selection), "--out-dir", str(out), "-j8"],
                       cwd=ROOT, check=True, timeout=180)
        verify(out)


if __name__ == "__main__":
    main()
