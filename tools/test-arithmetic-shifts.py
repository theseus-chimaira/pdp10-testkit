#!/usr/bin/env python3
"""Replay existing native ASH boundary and trap fixtures with p10run."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="arithmetic-shifts.", dir=TMP))
RUNNER = PREFIX / "bin/p10run"
# The selected backend overrides are intentional: test the installed
# backends by default, or an explicitly selected emulator candidate.
CASES = (
    ("pdp6", "simh", "boundaries"),
    ("pdp6", "aap", "boundaries"),
    ("ka10", "simh", "boundaries"),
    ("ka10", "pcjs", "boundaries"),
    ("ki10", "simh", "boundaries"),
    ("kl10", "simh", "boundaries"),
    ("ks10", "simh", "boundaries"),
    ("ki10", "simh", "trap"),
    ("kl10", "simh", "trap"),
    ("ks10", "simh", "trap"),
)
print("Evidence:", WORK, flush=True)
failed = []
for cpu, backend, fixture in CASES:
    name = "-".join((cpu, backend, fixture))
    out = WORK / name
    cmd = [str(RUNNER), "--machine", cpu, "--emulator", backend,
           "--mode", "deposit", "--exec-mode", "step",
           "--step-limit", "150000", "--timeout", "30",
           "--workdir", str(out), "--name", "guest",
           "--expect", "fail_id=0",
           str(ROOT / ("tests/semantic/p10-ash-" + fixture + ".s"))]
    result = subprocess.run(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    (WORK / (name + ".log")).write_text(result.stdout)
    report = out / "guest.report.txt"
    body = report.read_text() if report.is_file() else ""
    halted = ("termination=HALT\n" in body if backend != "simh"
              else "HALT instruction" in body)
    passed = result.returncode == 0 and "result=PASS\n" in body and halted
    if not passed:
        failed.append(name)
    print(name + (": PASS" if passed else ": FAIL"), flush=True)
print("%d/%d configurations PASS" % (len(CASES) - len(failed), len(CASES)))
raise SystemExit(bool(failed))
