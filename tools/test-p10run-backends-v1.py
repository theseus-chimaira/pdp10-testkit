#!/usr/bin/env python3
"""Installed alternate-emulator backend regression; no canonical matrix mutation."""
import os
from pathlib import Path
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

PREFIX = Path(os.environ["PDP10_PREFIX"]).resolve()
TMP = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="p10run-backend-regression-v1.", dir=TMP))
RUNNER = PREFIX / "bin" / "p10run"
ENV = dict(os.environ, PDP10_PREFIX=str(prepare_script_prefix(WORK, PREFIX, "gcc")))
# Use the installed backends, not accidental development overrides.
for key in ("P10RUN_JS_RUNNER", "P10RUN_PDP10_JS", "P10RUN_PCJS",
            "P10RUN_EMULATOR", "P10RUN_NATIVE_RUNNER", "SIMH_PC_REG"):
    ENV.pop(key, None)

SMOKE = """
.text
.globl __start
.globl got
.globl neg34
.globl neg35
.globl neg36
.globl pos35
.globl zero
__start:
    movei 1,7
    addi 1,5
    movem 1,got
    move 1,minimum
    ash 1,-42
    movem 1,neg34
    move 1,minimum
    ash 1,-43
    movem 1,neg35
    move 1,minimum
    ash 1,-44
    movem 1,neg36
    move 1,maximum
    ash 1,-43
    movem 1,pos35
    move 1,120
    movem 1,zero
    jrst 4,0
.data
minimum:
    .word 0400000000000
maximum:
    .word 0377777777777
got:
    .word 0
neg34:
    .word 0
neg35:
    .word 0
neg36:
    .word 0
pos35:
    .word 0
zero:
    .word 0
"""
LOOP = """
.text
.globl __start
.globl got
__start:
    jrst __start
.data
got:
    .word 0
"""
LOW = LOOP.replace("jrst __start", "jrst 20")
UNDEFINED = LOOP.replace("jrst __start", ".word 0")

def fixture(name, text):
    src = WORK / (name + ".s")
    src.write_text(text, encoding="ascii")
    return src

def run(name, cpu, backend, source, expected, result=0, stop=None,
        extra=(), env=None):
    out = WORK / name
    cmd = [str(RUNNER), "--machine", cpu, "--mode", "deposit",
           "--step-limit", "100", "--timeout", "10",
           "--workdir", str(out), "--name", "guest",
           "--emulator", backend]
    for assertion in expected:
        cmd.extend(("--expect", assertion))
    cmd.extend(extra)
    cmd.append(str(source))
    p = subprocess.run(cmd, env=ENV if env is None else env, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=30)
    (WORK / (name + ".log")).write_text(p.stdout, encoding="utf8")
    assert p.returncode == result, (name, p.returncode, result, p.stdout)
    if stop is not None:
        report = (out / "guest.report.txt").read_text(encoding="utf8")
        assert "termination=" + stop + "\n" in report, (name, report)
        assert ("result=PASS\n" if result == 0 else "result=FAIL\n") in report
    print(name + ": PASS", flush=True)
    return out

def addsub_carry_flags(cpu, backend, env=None):
    # DEC processor reference manual, fixed-point arithmetic: CRY0 is
    # the carry out of the sign bit, CRY1 the carry into it. These are
    # explicit raw-word oracles, including subtraction of zero and MIN.
    vectors = (
        ("add", 0o377777777777, 1, 0o400000000000, 0o100000),
        ("add", 0o400000000000, 0o400000000000, 0, 0o200000),
        ("add", 0o777777777777, 1, 0, 0o300000),
        ("add", 1, 2, 3, 0),
        ("sub", 0, 0o400000000000, 0o400000000000, 0o100000),
        ("sub", 0o400000000000, 1, 0o377777777777, 0o200000),
        ("sub", 1, 2, 0o777777777777, 0),
        ("sub", 1, 1, 0, 0o300000),
        ("sub", 0o777777777777, 0, 0o777777777777, 0o300000),
        ("sub", 0, 0, 0, 0o300000),
    )
    text = [".text", ".globl __start"]
    data = [".data"]
    checks = []
    for i in range(len(vectors)):
        text.extend((".globl result%d" % i, ".globl flags%d" % i))
    text.append("__start:")
    for i, (op, a, b, result, flags) in enumerate(vectors):
        # PDP-6 SUB complements both carry flags relative to the PDP-10.
        # See 10TO6.TED, Differences in the Subtract Algorithm.
        if cpu == "pdp6" and op == "sub":
            flags ^= 0o300000
        text.extend(("    jfcl 17,clear%d" % i, "clear%d:" % i,
                     "    move 1,a%d" % i, "    %s 1,b%d" % (op, i),
                     "    movem 1,result%d" % i, "    jsp 3,saved%d" % i,
                     "saved%d:" % i, "    hlrz 3,3", "    andi 3,0300000",
                     "    movem 3,flags%d" % i))
        data.extend(("a%d: .word 0%012o" % (i, a),
                     "b%d: .word 0%012o" % (i, b),
                     "result%d: .word 0" % i, "flags%d: .word 0" % i))
        checks.extend(("result%d=%o" % (i, result), "flags%d=%o" % (i, flags)))
    text.append("    jrst 4,0")
    source = fixture("carry-flags-v2", "\n".join(text + data) + "\n")
    simh = run(cpu + "-carry-simh", cpu, "simh", source, checks,
               extra=("--step-limit", "200"), env=env)
    other = run(backend + "-carry", cpu, backend, source, checks,
                stop="HALT", extra=("--step-limit", "200"), env=env)
    assert (simh / "guest.dxr").read_bytes() == (other / "guest.dxr").read_bytes()


def pdp6_divide_words(backend, env=None):
    # DEC Type 166 vol. 2 fig. 4-12, DST0--DST10B:
    # IDIV loses the sign-bit-only minimum dividend during setup.
    # Preserve the hardware model and use the complete signed pair
    # for DIV. The AAP-only raw IDIV check is not a C arithmetic test.
    source = fixture("pdp6-div-min-v2", """
.text
.globl __start
.globl q2
.globl r2
.globl qneg2
.globl rneg2
.globl q3
.globl r3
.globl qmin
.globl rmin
.globl idiv_q
.globl idiv_r
__start:
    move 1,minimum
    move 2,1
    ash 1,-43
    divi 1,2
    movem 1,q2
    movem 2,r2
    move 1,minimum
    move 2,1
    ash 1,-43
    div 1,minus_two
    movem 1,qneg2
    movem 2,rneg2
    move 1,minimum
    move 2,1
    ash 1,-43
    divi 1,3
    movem 1,q3
    movem 2,r3
    move 1,minimum
    move 2,1
    ash 1,-43
    div 1,minimum
    movem 1,qmin
    movem 2,rmin
    move 1,minimum
    movei 2,123
    idivi 1,2
    movem 1,idiv_q
    movem 2,idiv_r
    jrst 4,0
.data
minimum: .word 0400000000000
minus_two: .word -2
q2: .word 0
r2: .word -1
qneg2: .word 0
rneg2: .word -1
q3: .word 0
r3: .word 0
qmin: .word 0
rmin: .word -1
idiv_q: .word -1
idiv_r: .word -1
""")
    checks = ("q2=600000000000", "r2=0",
              "qneg2=200000000000", "rneg2=0",
              "q3=652525252526", "r3=777777777776",
              "qmin=1", "rmin=0")
    if backend == "aap":
        checks += ("idiv_q=0", "idiv_r=0")
    return run(backend + "-pdp6-div-min", "pdp6", backend, source,
               checks, stop=None if backend == "simh" else "HALT", env=env)



def main():
    addsub_carry_flags("pdp6", "aap")
    addsub_carry_flags("ka10", "pcjs")
    addsub_carry_flags("ki10", "pdp10-js")
    addsub_carry_flags("ks10", "ts10")
    pdp6_divide_words("simh")
    pdp6_divide_words("aap")
    smoke = fixture("smoke-v1", SMOKE)
    loop = fixture("loop-v1", LOOP)
    low = fixture("low-v1", LOW)
    undefined = fixture("undefined-v1", UNDEFINED)
    checks = ("got=14", "neg34=777777777776", "neg35=777777777777",
              "neg36=777777777777", "pos35=0", "zero=0")
    for cpu, backend in (("pdp6", "aap"), ("ka10", "pcjs"),
                         ("ki10", "pdp10-js"), ("ks10", "klh10"),
                         ("ks10", "klh10-its"), ("ks10", "ts10")):
        simh = run(cpu + "-" + backend + "-simh", cpu, "simh", smoke, checks)
        other = run(cpu + "-" + backend, cpu, backend, smoke, checks,
                    stop="HALT")
        assert (simh / "guest.dxr").read_bytes() == (other / "guest.dxr").read_bytes()
        run(backend + "-wrong-word", cpu, backend, smoke, ("got=15",),
            result=1, stop="HALT")
        run(backend + "-limit", cpu, backend, loop, ("got=0",),
            result=124, stop="STEP_LIMIT")
        run(backend + "-low", cpu, backend, low, ("got=0",),
            result=1, stop="LOW_CORE")
    run("pcjs-undefined", "ka10", "pcjs", undefined, ("got=0",),
        result=1, stop="UNIMPLEMENTED")
    run("ki10-wall-limit", "ki10", "pdp10-js", loop, ("got=0",),
        result=124, stop="WALL_TIMEOUT",
        extra=("--step-limit", "1000000000", "--timeout", "1"))
    # These are deliberate protocol mutations, not simulated guest results.
    labels = (WORK / "ka10-pcjs" / "guest.labels").read_text().splitlines()
    got_address = next(line.split()[1] for line in labels if line.split()[0] == "got")
    correct = "P10RUN_WORD_V1 0 %06o 000000000014" % int(got_address, 8)
    for name, response in (
        ("missing", "P10RUN_STOP_V1 HALT 000000 4"),
        ("wrong-address", "P10RUN_STOP_V1 HALT 000000 4\nP10RUN_WORD_V1 0 000000 000000000014"),
        ("extra", "P10RUN_STOP_V1 HALT 000000 4\n" + correct + "\nEXTRA"),
    ):
        fake = WORK / ("invalid-backend-" + name + "-v1")
        fake.write_text("#!/bin/sh\ncat <<'EOF'\n" + response + "\nEOF\n",
                        encoding="ascii")
        fake.chmod(0o755)
        run("protocol-" + name, "ka10", "pcjs", smoke, ("got=14",),
            result=125, stop="PROTOCOL_ERROR",
            env=dict(ENV, P10RUN_JS_RUNNER=str(fake)))
    p = subprocess.run([str(RUNNER), "--machine", "ks10", "--emulator",
                        "pcjs", "--mode", "deposit", str(smoke)],
                       env=ENV, capture_output=True, text=True, timeout=10)
    assert p.returncode != 0 and "requires --machine ka10" in p.stderr
    print("unsupported CPU/backend: PASS")
    print("evidence=" + str(WORK))

if __name__ == "__main__":
    main()
