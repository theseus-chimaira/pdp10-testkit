#!/usr/bin/env python3
"""Reproduce the existing minimum-RAM range calibration with p10run."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "refs/asm-minimal"
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="asm-minimal.", dir=TMP))
ENV = dict(os.environ, P10PERF_AAP_V2="1")
DRIVER = WORK / "driver.s"
with DRIVER.open("wb") as stream:
    subprocess.run([sys.executable, str(REF / "range-driver.py")],
                   stdout=stream, check=True)
print("Evidence:", WORK, flush=True)
for variant in ("branch", "skip", "increment"):
    source = REF / ("range-" + variant + ".s")
    obj = WORK / (variant + ".dobj")
    subprocess.run([str(PREFIX / "bin/das"), "-K", "-C", "-T",
                    str(WORK), "-O", str(obj), str(source)], check=True)
    for cpu, backend in (("pdp6", "simh"), ("pdp6", "aap"),
                         ("ka10", "simh")):
        name = "-".join((variant, cpu, backend))
        out = WORK / name
        cmd = [str(PREFIX / "bin/p10run"), "--machine", cpu,
               "--emulator", backend, "--mode", "deposit",
               "--exec-mode", "step", "--step-limit", "150000",
               "--timeout", "90", "--workdir", str(out), "--name",
               "guest", "--expect", "fail_id=0", str(DRIVER), str(source)]
        result = subprocess.run(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, env=ENV)
        (WORK / (name + ".log")).write_text(result.stdout)
        if result.returncode:
            raise SystemExit(name + ": p10run failed; see evidence")
        body = (out / "guest.report.txt").read_text()
        halted = ("termination=HALT\n" in body if backend == "aap"
                  else "HALT instruction" in body)
        assert halted and "result=PASS\n" in body, name
        assert obj.read_bytes() == (
            out / ("p10run-002-range-" + variant + ".dobj")).read_bytes(), name
        _, sizes, _ = struct.unpack("<3Q", (out / "guest.dxr").read_bytes()[:24])
        print("%s: PASS image=%d BSS=%d" %
              (name, sizes >> 18, sizes & 0o777777), flush=True)
# Existing p10perf comparisons are diagnostic here. In particular,
# the equal-size increment variant is intentionally slower.
for first, second in (("branch", "skip"), ("skip", "increment")):
    reports = [WORK / (v + "-pdp6-aap/guest.report.txt")
               for v in (first, second)]
    result = subprocess.run([str(PREFIX / "bin/p10perf"), "compare",
                             "--same-workload", *map(str, reports)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, env=ENV)
    (WORK / (first + "-" + second + ".compare")).write_text(result.stdout)
    print("%s/%s p10perf exit=%d (see report)" %
          (first, second, result.returncode), flush=True)
print("9/9 native executions PASS")
