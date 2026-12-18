#!/usr/bin/env python3
"""Installed alternate-emulator backend regression; no canonical matrix mutation."""
import os
from pathlib import Path
import select
import signal
import subprocess
import tempfile
import time

from compiler_stdlib_prefix import prepare_script_prefix

PREFIX = Path(os.environ["PDP10_PREFIX"]).resolve()
TMP = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="p10run-backend-regression.", dir=TMP))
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
# Exercise the real executive CTY mailbox and WRAPR, not a libc stub.
TS10_CONSOLE = """
.text
.globl __start
.globl empty_flags
.globl first_mailbox
.globl last_mailbox
.globl done_flags
__start:
    .word 0700200012000
    .word 0700240000001
    andi 1,020
    movem 1,empty_flags
    movei 1,0501
    movem 1,033
    .word 0700200012000
    move 1,033
    movem 1,first_mailbox
    movei 1,0502
    movem 1,033
    .word 0700200012000
    movei 1,0412
    movem 1,033
    .word 0700200012000
    move 1,033
    movem 1,last_mailbox
    .word 0700240000001
    andi 1,020
    movem 1,done_flags
    jrst 4,0
.data
empty_flags:
    .word -1
first_mailbox:
    .word -1
last_mailbox:
    .word -1
done_flags:
    .word 0
"""


# Long BLT must not exhaust a per-instruction host pulse guard.
AAP_LONG_BLT = """
.text
.globl __start
.globl first
.globl middle
.globl last
.globl guard
__start:
    movei 1,123456
    movem 1,20000
    movei 1,654321
    movem 1,200000
    move 2,pointer
    blt 2,177777
    move 1,20000
    movem 1,first
    move 1,100000
    movem 1,middle
    move 1,177777
    movem 1,last
    move 1,200000
    movem 1,guard
    jrst 4,0
.data
pointer:
    .word 020000020001
first:
    .word 0
middle:
    .word 0
last:
    .word 0
guard:
    .word 0
"""

KI10_DFSB_CANCELLATION = """
.text
.globl __start
.globl negative_hi
.globl negative_lo
.globl positive_hi
.globl positive_lo
.globl zero_hi
.globl zero_lo
__start:
    dmove 1,predecessor
    dfsb 1,one
    dmovem 1,negative_hi
    dmove 1,one
    dfsb 1,predecessor
    dmovem 1,positive_hi
    dmove 1,one
    dfsb 1,one
    dmovem 1,zero_hi
    jrst 4,0
.data
predecessor:
    .word 0200777777777
    .word 0377777777777
one:
    .word 0201400000000
    .word 0
negative_hi:
    .word 0
negative_lo:
    .word 0
positive_hi:
    .word 0
positive_lo:
    .word 0
zero_hi:
    .word -1
zero_lo:
    .word -1
"""

KLH10_COUNTED_HALT = """
.text
.globl __start
.globl got
__start:
    movei 1,7
    addi 1,5
    movem 1,got
    jrst 4,0
.data
got:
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
# Zero is a valid monitor UUO on the KA10. Use an unsupported
# device operation to exercise the UNIMPLEMENTED backend stop.
UNDEFINED = LOOP.replace("jrst __start", "coni 10,0")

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

def backend_process_cleanup(source):
    # EOF on this inherited pipe proves that both adapter and simulator
    # stopped, even on hosts where init has not yet reaped the orphan.
    fake = WORK / "waiting-backend"
    fake.write_text("""#!/usr/bin/env python3
import os, subprocess, sys
from pathlib import Path
child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'],
                         pass_fds=(int(os.environ['TEST_PIPE']),))
Path(os.environ['TEST_MARKER']).write_text('%d %d' % (os.getpid(), child.pid))
child.wait()
""", encoding="ascii")
    fake.chmod(0o755)
    for mode in ("timeout", "signal"):
        marker = WORK / ("backend-" + mode + ".pids")
        out = WORK / ("cleanup-" + mode)
        read_fd, write_fd = os.pipe()
        env = dict(ENV, P10RUN_NATIVE_RUNNER=str(fake), TEST_PIPE=str(write_fd),
                   TEST_MARKER=str(marker))
        cmd = [str(RUNNER), "--machine", "pdp6", "--mode", "deposit",
               "--emulator", "pdp6-rtl", "--exec-mode", "step",
               "--step-limit", "100", "--timeout",
               "2" if mode == "timeout" else "30", "--workdir", str(out),
               "--name", "guest", "--expect", "got=14", str(source)]
        proc = None
        try:
            proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, pass_fds=(write_fd,))
            os.close(write_fd)
            write_fd = None
            deadline = time.monotonic() + 15
            while not marker.is_file() or not marker.read_text().strip():
                assert proc.poll() is None and time.monotonic() < deadline, mode
                time.sleep(0.01)
            if mode == "signal":
                proc.send_signal(signal.SIGTERM)
            output, _ = proc.communicate(timeout=10)
            (WORK / ("cleanup-" + mode + ".log")).write_bytes(output)
            assert proc.returncode == (124 if mode == "timeout" else 143), output
            if mode == "timeout":
                report = (out / "guest.report.txt").read_text()
                assert "termination=WALL_TIMEOUT\n" in report, report
            assert select.select([read_fd], [], [], 2)[0], (mode, "orphan retained pipe")
            assert os.read(read_fd, 1) == b"", mode
            print("backend-process-cleanup-" + mode + ": PASS", flush=True)
        finally:
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait()
            if marker.is_file() and not select.select([read_fd], [], [], 0)[0]:
                for pid in marker.read_text().split():
                    try:
                        os.kill(int(pid), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            if write_fd is not None:
                os.close(write_fd)
            os.close(read_fd)


def ts10_console(env=None):
    source = fixture("ts10-console", TS10_CONSOLE)
    out = run("ts10-console", "ks10", "ts10", source,
              ("empty_flags=0", "first_mailbox=0", "last_mailbox=0",
               "done_flags=20"), stop="HALT", env=env)
    diagnostics = (out / "guest-backend.stderr").read_bytes()
    assert diagnostics.splitlines().count(b"AB") == 1, diagnostics


def aap_long_blt(env=None):
    source = fixture("aap-long-blt", AAP_LONG_BLT)
    checks = ("first=123456", "middle=123456", "last=123456", "guard=654321")
    run("long-blt-simh", "pdp6", "simh", source, checks)
    run("long-blt-aap", "pdp6", "aap", source, checks, stop="HALT",
        extra=("--timeout", "20"), env=env)


def ki10_dfsb_cancellation(env=None):
    source = fixture("dfsb-cancellation", KI10_DFSB_CANCELLATION)
    # DEC KI10 maintenance manual, section 8.6.3: positive cancellation
    # with zero ARX-AR is zero; negative cancellation retains the remainder.
    checks = ("negative_hi=674400000000", "negative_lo=0",
              "positive_hi=0", "positive_lo=0", "zero_hi=0", "zero_lo=0")
    run("cancellation-simh", "ki10", "simh", source, checks)
    run("cancellation-js", "ki10", "pdp10-js", source, checks,
        stop="HALT", env=env)


def klh10_counted_step(backend, env=None):
    halt = fixture("klh10-counted-halt", KLH10_COUNTED_HALT)
    loop = fixture("klh10-counted-loop", LOOP)
    low = fixture("klh10-counted-low", LOW)
    for tag, source, check, budget, result, reason in (
        ("before-halt", halt, "got=14", 3, 124, "STEP_LIMIT"),
        ("exact-halt", halt, "got=14", 4, 0, "HALT"),
        ("exact-low", low, "got=0", 1, 1, "LOW_CORE"),
        ("million", loop, "got=0", 1000000, 124, "STEP_LIMIT"),
    ):
        out = run(backend + "-counted-" + tag, "ks10", backend, source,
                  (check,), result=result, stop=reason,
                  extra=("--step-limit", str(budget)), env=env)
        record = (out / "guest.out").read_text(encoding="ascii").splitlines()[0]
        assert record.split()[-1] == str(budget), (backend, tag, record)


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
    source = fixture("carry-flags", "\n".join(text + data) + "\n")
    simh = run(cpu + "-carry-simh", cpu, "simh", source, checks,
               extra=("--step-limit", "200"), env=env)
    other = run(backend + "-carry", cpu, backend, source, checks,
                stop="HALT", extra=("--step-limit", "200"), env=env)
    assert (simh / "guest.dxr").read_bytes() == (other / "guest.dxr").read_bytes()


def ks10_adjbp_phase(backend, env=None):
    # KS10 microcode V117/V124, ADJBP5: subtract the original byte
    # phase as well as R*S. Use a noncanonical 8-bit pointer (P=26).
    source = fixture("ks10-adjbp-phase", """
.text
.globl __start
.globl same
.globl next
.globl previous
.globl next_word
__start:
    setz 1,
    adjbp 1,pointer
    movem 1,same
    movei 1,1
    adjbp 1,pointer
    movem 1,next
    move 1,minus_one
    adjbp 1,pointer
    movem 1,previous
    movei 1,4
    adjbp 1,pointer
    movem 1,next_word
    jrst 4,0
.data
pointer: .word 0321000002000
minus_one: .word -1
same: .word 0
next: .word 0
previous: .word 0
next_word: .word 0
""")
    checks = ("same=321000002000", "next=221000002000",
              "previous=021000001777", "next_word=321000002001")
    return run(backend + "-adjbp-phase", "ks10", backend, source, checks,
               stop=None if backend == "simh" else "HALT", env=env)


def pcjs_console(env=None):
    # DEC 1968 System Reference Manual, section 3.3: Busy/Done,
    # conditional skips and the internal Test connection.
    source = fixture("pcjs-cty", """
.text
.globl __start
.globl reset_flags
.globl busy_flags
.globl done_flags
.globl test_flags
.globl received
.globl after_read
.globl skip_count
__start:
    cono 0120,0
    coni 0120,reset_flags
    movei 1,0101
    datao 0120,1
    coni 0120,busy_flags
wait_tx:
    conso 0120,010
    jrst wait_tx
    coni 0120,done_flags
    setzm skip_count
    consz 0120,020
    aos skip_count
    cono 0120,0200
    cono 0120,04000
    movei 1,0302
    datao 0120,1
wait_rx:
    conso 0120,040
    jrst wait_rx
    coni 0120,test_flags
    datai 0120,received
    coni 0120,after_read
    jrst 4,0
.data
reset_flags: .word -1
busy_flags: .word -1
done_flags: .word -1
test_flags: .word -1
received: .word -1
after_read: .word -1
skip_count: .word -1
""")
    checks = ("reset_flags=0", "busy_flags=20", "done_flags=10",
              "test_flags=4050", "received=302", "after_read=4010",
              "skip_count=0")
    out = run("pcjs-cty", "ka10", "pcjs", source, checks, stop="HALT",
              extra=("--step-limit", "300000"), env=env)
    assert (out / "guest-backend.stderr").read_bytes() == b"A"


def ka10_float_words(backend, env=None):
    # Single-precision raw words: rounding, cancellation, divide check,
    # exponent wrap and FSC. DCK and FXU are sticky across JFCL 17.
    source = fixture("ka10-float-words", """.text
.globl __start
.globl r0
.globl f0
.globl r1
.globl f1
.globl r2
.globl f2
.globl r3
.globl f3
.globl r4
.globl f4
.globl r5
.globl f5
.globl r6
.globl f6
.globl r7
.globl f7
.globl r8
.globl f8
.globl r9
.globl f9
.globl r10
.globl f10
.globl r11
.globl f11
.globl r12
.globl f12
__start:
    jfcl 17,.+1
    move 1,a0
    fadr 1,b0
    movem 1,r0
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f0
    jfcl 17,.+1
    move 1,a1
    fsbr 1,b1
    movem 1,r1
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f1
    jfcl 17,.+1
    move 1,a2
    fmpr 1,b2
    movem 1,r2
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f2
    jfcl 17,.+1
    move 1,a3
    fdvr 1,b3
    movem 1,r3
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f3
    jfcl 17,.+1
    move 1,a4
    fadr 1,b4
    movem 1,r4
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f4
    jfcl 17,.+1
    move 1,a5
    fsbr 1,b5
    movem 1,r5
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f5
    jfcl 17,.+1
    move 1,a6
    fadr 1,b6
    movem 1,r6
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f6
    jfcl 17,.+1
    move 1,a7
    fdvr 1,b7
    movem 1,r7
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f7
    jfcl 17,.+1
    move 1,a8
    fadr 1,b8
    movem 1,r8
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f8
    jfcl 17,.+1
    move 1,a9
    fmpr 1,b9
    movem 1,r9
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f9
    jfcl 17,.+1
    move 1,a10
    fsc 1,233
    movem 1,r10
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f10
    jfcl 17,.+1
    move 1,a11
    fsc 1,777777
    movem 1,r11
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f11
    jfcl 17,.+1
    move 1,a12
    fadr 1,b12
    movem 1,r12
    jsp 3,.+1
    hlrz 3,3
    andi 3,0740140
    movem 3,f12
    jrst 4,0
.data
a0: .word 0201400000000
b0: .word 0201400000000
r0: .word 0
f0: .word 0
a1: .word 0201400000000
b1: .word 0201400000000
r1: .word 0
f1: .word 0
a2: .word 0201600000000
b2: .word 0200400000000
r2: .word 0
f2: .word 0
a3: .word 0201400000000
b3: .word 0202400000000
r3: .word 0
f3: .word 0
a4: .word 0576400000000
b4: .word 0146400000000
r4: .word 0
f4: .word 0
a5: .word 0201400000000
b5: .word 0146400000000
r5: .word 0
f5: .word 0
a6: .word 0201400000000
b6: .word 0146400000000
r6: .word 0
f6: .word 0
a7: .word 0201400000000
b7: .word 0000000000000
r7: .word 0
f7: .word 0
a8: .word 0377777777777
b8: .word 0377777777777
r8: .word 0
f8: .word 0
a9: .word 0001400000000
b9: .word 0001400000000
r9: .word 0
f9: .word 0
a10: .word 0000000000001
b10: .word 0000000000233
r10: .word 0
f10: .word 0
a11: .word 0201400000000
b11: .word 0000000777777
r11: .word 0
f11: .word 0
a12: .word 0577000000000
b12: .word 0000400000000
r12: .word 0
f12: .word 0
""")
    expected = (('202400000000', '0'), ('0', '0'), ('200600000000', '0'), ('200400000000', '0'), ('577000000001', '0'), ('200777777777', '0'), ('201400000001', '0'), ('201400000000', '440040'), ('000777777777', '440040'), ('201400000000', '440140'), ('201400000000', '140'), ('200400000000', '140'), ('576400000000', '140'))
    checks = tuple(c for i, (r, f) in enumerate(expected)
                   for c in ("r%d=%s" % (i, r), "f%d=%s" % (i, f)))
    return run(backend + "-float-words", "ka10", backend, source, checks,
               stop=None if backend == "simh" else "HALT",
               extra=("--step-limit", "500"), env=env)



def ashc_words(cpu, backend, env=None):
    # Independent integer oracle for the concatenated 70 magnitude bits.
    # A nonzero shift copies the high sign into the low sign; a zero
    # shift preserves both original words. DEC System Reference Manual, p. 2-32.
    limb = 1 << 35
    mask = limb * limb - 1
    counts = (0, 1, 34, 35, 36, 69, 70, 71, -1, -34, -35, -36,
              -69, -70, -71, 257, -257, 256, -256)
    operands = ((0o123456701234, 0o654321076543),
                (0o623456701234, 0o254321076543),
                (0, 1), (2 * limb - 1, 2 * limb - 1))
    for i, (a, b) in enumerate(operands):
        text = [".text", ".globl __start"]
        data = [".data"]
        checks = []
        for j in range(len(counts)):
            text.extend((".globl h%d" % j, ".globl l%d" % j))
        text.append("__start:")
        for j, count in enumerate(counts):
            # EA sign and low eight bits form a signed nine-bit count.
            n = (count & 255) - (256 if count < 0 else 0)
            value = (a % limb) * limb + b % limb
            negative = a >= limb
            sign = limb if negative else 0
            if negative:
                value -= limb * limb
            if n:
                value = ((value << n) if n > 0 else (value >> -n)) & mask
                hi, lo = sign + (value >> 35), sign + (value % limb)
            else:
                hi, lo = a, b
            text.extend(("    move 1,aa", "    move 2,bb",
                         "    ashc 1,0%06o" % (count % (1 << 18)),
                         "    movem 1,h%d" % j, "    movem 2,l%d" % j))
            data.extend(("h%d: .word 0" % j, "l%d: .word 0" % j))
            checks.extend(("h%d=%o" % (j, hi), "l%d=%o" % (j, lo)))
        text.append("    jrst 4,0")
        data.extend(("aa: .word 0%012o" % a, "bb: .word 0%012o" % b))
        source = fixture("%s-ashc-%d" % (cpu, i), "\n".join(text + data) + "\n")
        run("%s-ashc-%s-%d" % (cpu, backend, i), cpu, backend, source,
            checks, stop=None if backend == "simh" else "HALT",
            extra=("--step-limit", "300"), env=env)



def shift_boundary_words(cpu, backend, env=None):
    # Positive low-count zero must preserve both words; negative zero
    # low bits denote a 256-place right count on PDP-10 CPUs.
    limb = 1 << 35
    word = 2 * limb
    code = ['.text', '.globl __start']
    data = ['.data']
    body = ['__start:']
    checks = []
    n = 0
    for a, b in ((0o123456701234, 0o654321076543),
                 (0o623456701234, 0o254321076543)):
        data.extend(('a%d: .word 0%012o' % (n, a), 'b%d: .word 0%012o' % (n, b)))
        start = n
        for ea in (0o400, 0o400000, 0o777400):
            count = (ea & 255) - (256 if ea & 0o400000 else 0)
            for op in ('ash', 'rot', 'lsh', 'ashc', 'rotc', 'lshc'):
                hi, lo = a, b
                if count:
                    if op == 'ash':
                        hi = word - 1 if a >= limb else 0
                    elif op == 'ashc':
                        hi = lo = word - 1 if a >= limb else 0
                    elif op == 'lsh':
                        hi = 0
                    elif op == 'lshc':
                        hi = lo = 0
                    else:
                        width = 72 if op == 'rotc' else 36
                        value = a * word + b if width == 72 else a
                        k = count % width
                        value = ((value << k) | (value >> (width - k))) & ((1 << width) - 1)
                        hi, lo = divmod(value, word) if width == 72 else (value, b)
                code.extend(('.globl h%d' % n, '.globl l%d' % n))
                body.extend(('    move 1,a%d' % start, '    move 2,b%d' % start,
                             '    %s 1,0%06o' % (op, ea), '    movem 1,h%d' % n,
                             '    movem 2,l%d' % n))
                data.extend(('h%d: .word -1' % n, 'l%d: .word -1' % n))
                checks.extend(('h%d=%o' % (n, hi), 'l%d=%o' % (n, lo)))
                n += 1
    body.append('    jrst 4,0')
    src = fixture('shift-boundary-v50', '\n'.join(code + body + data) + '\n')
    return run(cpu + '-shift-boundary-' + backend, cpu, backend, src, checks,
               stop=None if backend == 'simh' else 'HALT',
               extra=('--step-limit', '400'), env=env)


def ki10_dfmp_carry(backend, env=None):
    # The low fraction rounding carry belongs in the high fraction,
    # not in the redundant sign bit. The product feeds DFDV.
    source = fixture("ki10-dfmp-dfdv", """
.text
.globl __start
.globl product_hi
.globl product_lo
.globl quotient_hi
.globl quotient_lo
__start:
    dmove 1,x
    dfmp 1,hundred
    dmovem 1,product_hi
    dfdv 1,fortyfive
    dmovem 1,quotient_hi
    jrst 4,0
.data
x: .word 0206435463146
   .word 0146314631463
hundred: .word 0207620000000
         .word 0
fortyfive: .word 0206550000000
           .word 0
product_hi: .word 0
product_lo: .word 0
quotient_hi: .word 0
quotient_lo: .word 0
""")
    checks = ("product_hi=214676200000", "product_lo=0",
              "quotient_hi=207475252525", "quotient_lo=125252525252")
    return run(backend + "-dfmp-carry", "ki10", backend, source, checks,
               stop=None if backend == "simh" else "HALT", env=env)



def pdp6_divide_words(backend, env=None):
    # DEC Type 166 vol. 2 fig. 4-12, DST0--DST10B:
    # IDIV loses the sign-bit-only minimum dividend during setup.
    # Preserve the hardware model and use the complete signed pair
    # for DIV. The AAP-only raw IDIV check is not a C arithmetic test.
    source = fixture("pdp6-div-min", """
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
    checks += ("idiv_q=0", "idiv_r=0")
    return run(backend + "-pdp6-div-min", "pdp6", backend, source,
               checks, stop=None if backend == "simh" else "HALT", env=env)


def main():
    ts10_console()
    pcjs_console()
    ka10_float_words("simh")
    ka10_float_words("pcjs")
    aap_long_blt()
    ki10_dfsb_cancellation()
    addsub_carry_flags("ka10", "pcjs")
    addsub_carry_flags("ki10", "pdp10-js")
    ashc_words("ki10", "simh")
    ashc_words("ki10", "pdp10-js")
    ashc_words("ka10", "simh")
    ashc_words("ka10", "pcjs")
    for cpu in ('ka10', 'ki10', 'kl10', 'ks10'):
        shift_boundary_words(cpu, 'simh')
    shift_boundary_words('ka10', 'pcjs')
    shift_boundary_words('ki10', 'pdp10-js')
    ki10_dfmp_carry("simh")
    ki10_dfmp_carry("pdp10-js")
    addsub_carry_flags("ks10", "ts10")
    addsub_carry_flags("pdp6", "aap")
    pdp6_divide_words("simh")
    pdp6_divide_words("aap")
    ks10_adjbp_phase("simh")
    ks10_adjbp_phase("ts10")
    klh10_counted_step("klh10")
    klh10_counted_step("klh10-its")
    smoke = fixture("smoke", SMOKE)
    backend_process_cleanup(smoke)
    loop = fixture("loop", LOOP)
    low = fixture("low", LOW)
    undefined = fixture("undefined", UNDEFINED)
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
        fake = WORK / ("invalid-backend-" + name + "")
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
