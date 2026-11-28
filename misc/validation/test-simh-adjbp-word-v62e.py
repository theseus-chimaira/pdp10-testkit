#!/usr/bin/env python3
"""Check local ADJBP against a full signed-36-bit integer oracle.

No compiler-generated code and no memory dereference through the
adjusted pointer: address arithmetic, including wrap, is the subject.
"""
import os
import pathlib
import random
import subprocess
import tempfile
import sys

ROOT = pathlib.Path(os.environ.get("PDP10_TESTKIT_ROOT",
                                  str(pathlib.Path(__file__).resolve().parents[2])))
PREFIX = pathlib.Path(os.environ.get("PDP10_PREFIX", str(pathlib.Path.home()/"cross")))
sys.path.insert(0, str(ROOT / "tools"))
from compiler_stdlib_prefix_v1 import prepare_script_prefix

MASK = (1 << 36) - 1
HALF = (1 << 18) - 1

def row(size, p, base, count, control=0):
    """Use DEC's byte-array position and alignment, not SIMH's algorithm."""
    pointer = (p << 30) | (size << 24) | (control << 18) | base
    if not size:
        return count & MASK, pointer, pointer
    alignment = (36-p) % size
    perword = (36-alignment) // size
    slot = (36-p) // size - 1
    delta, slot = divmod(slot+count, perword)
    result = ((36-alignment-size*(slot+1)) << 30) | (size << 24)
    result |= (control << 18) | ((base+delta) & HALF)
    return count & MASK, pointer, result

def vectors():
    # Include the 18-bit sign boundary, 32-bit host boundary, and
    # historical KCC regression value, in both directions.
    counts = (0,1,-1,131071,131072,262143,262144,-131072,-262144,
              2000000000,-2000000000,4294967297,-4294967297)
    for size in (6,7,8,9,18,36):
        for slot in (0,36//size-1):
            for count in counts:
                yield row(size,36-size*(slot+1),0o123456,count)
    rng = random.Random(62004)
    for _ in range(120):
        size = rng.randrange(1,37)
        slot = rng.randrange(36//size)
        count = rng.randrange(-(1<<34),(1<<34))
        base = rng.randrange(1<<18)
        yield row(size,36-size*(slot+1),base,count)
    # Alignment need not be zero. Include pointers just before the
    # first byte, nonzero I/X bits and address boundary crossing.
    for size in (3,6,7,8,9,11,17,18):
        for alignment in (0,1,size-1):
            if alignment+size > 36:
                continue
            for count in (0,1,-1,262144,-262144,2000000000,-2000000000):
                for base in (0,HALF):
                    yield row(size,36-alignment,base,count,0o23)
    for count in counts:
        yield row(0,0,0o123456,count)

def main():
    rows = list(vectors())
    asm = [".text",".globl main",".globl fail_id",".globl got",".globl want",
           "main:"," movei 10,table","loop:"," aos fail_id",
           " move 1,0(10)"," adjbp 1,1(10)"," came 1,2(10)"," jrst failed",
           " addi 10,3"," caie 10,table_end"," jrst loop"," setzm fail_id",
           " setz 1,"," popj 17,","failed:"," movem 1,got"," move 2,2(10)",
           " movem 2,want"," movei 1,1"," popj 17,",".data",
           "fail_id: .word 0","got: .word 0","want: .word 0","table:"]
    for v in rows:
        asm.extend(".word 0%012o" % w for w in v)
    asm.append("table_end:")
    tmp = pathlib.Path(os.environ.get("TMPDIR", str(pathlib.Path.home()/"tmp")))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="simh-adjbp-word-v62e.",dir=tmp) as path:
        d=pathlib.Path(path)
        env = os.environ.copy()
        env["PDP10_PREFIX"] = str(prepare_script_prefix(d, PREFIX, "kcc"))
        src=d/"oracle.s"
        src.write_text("\n".join(asm)+"\n",encoding="ascii")
        cpus = os.environ.get("P10TK_ADJBP_CPUS", "ks10").split(",")
        if not cpus or any(cpu not in ("ks10","kl10") for cpu in cpus):
            raise SystemExit("P10TK_ADJBP_CPUS must select ks10 and/or kl10")
        for cpu in cpus:
            result=subprocess.run([str(PREFIX/"bin/p10run"),"--machine",cpu,
                "--mode","deposit","--exec-mode","step","--step-limit","10000000",
                "--timeout","20","--workdir",str(d/cpu),"--name","adjbp-word",
                "--expect","__test_exit=0","--expect","fail_id=0",
                str(ROOT/"support/crt0-upstream-v1.s"),str(src)],
                capture_output=True,text=True,env=env)
            if result.returncode:
                print(result.stdout,result.stderr)
                report=d/cpu/"adjbp-word.report.txt"
                if report.exists():
                    print(report.read_text())
                raise SystemExit(result.returncode)
            print("%s: %d ADJBP cases passed" % (cpu,len(rows)),flush=True)

if __name__=="__main__":
    main()
