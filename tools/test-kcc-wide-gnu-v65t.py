#!/usr/bin/env python3
"""Check diagnosed GNU wide truncation and strict/narrow/decimal rejection."""
import os
import re
import shlex
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
KCC = Path(os.environ["PDP10_PREFIX"]) / "bin/kcc"
CASES = (
    ("hex", "0xffffffffffffffffffULL", True),
    ("signed_hex", "0xffffffffffffffffffLL", True),
    ("octal", "0777777777777777777777777ULL", True),
    ("binary", "0b1" + "0"*71 + "ULL", True),
    ("narrow", "0x1000000000UL", False),
    ("decimal", "2361183241434822606848ULL", False),
    ("bad_suffix", "0xffffffffffffffffffULLL", False),
)

def check_split(work):
    # Reuse the production phase source lists, rather than a surrogate
    # lexical decoder. Use short paths for the native-style KPT reader.
    source = Path(os.environ.get("KCC_SOURCE", Path.home() / "git/kcc")).resolve()
    harness = (ROOT / "misc/kcc-regression/kcc-phase-byte-identity-20261006.sh").read_text()
    cc = os.environ.get("HOSTCC", "cc")
    for kind, phase in (("cpp", "CPP"), ("kparse", "PARSE")):
        files = shlex.split(re.search("^" + kind + "_src='(.*)'$", harness, re.M)[1])
        subprocess.run([cc, "-std=c99", "-funsigned-char", "-O2",
                        "-DHOST_DAIMOS=1", "-DHOST_UNIX=0",
                        "-DKCC_PHASE_"+phase+"=1", *files,
                        str(ROOT/"misc/kcc-regression/host-daimos-path-v1.c"),
                        "-o", str(work/kind)], cwd=source, check=True, timeout=180)
    total = 0
    for case, literal, compatible in CASES:
        (work/"probe.c").write_text("unsigned long long v = "+literal+";\n")
        for mode in ("gnu99", "c99"):
            flags = ["-P"+mode, "-x=pdp6", "-m=gas"]
            with (work/"probe.kpt").open("wb") as stream:
                r = subprocess.run([str(work/"cpp"), *flags, "probe.c"],
                                   cwd=work, stdout=stream, stderr=subprocess.PIPE,
                                   timeout=30)
                assert r.returncode == 0, (case, mode, r.stderr)
            # KCPP defers the dialect-sensitive diagnostic; KPARSE owns it.
            r = subprocess.run([str(work/"kparse"), *flags, "-S",
                                "probe.kpt", "-o", "probe.kir"],
                               cwd=work, capture_output=True, text=True, timeout=30)
            log = r.stdout+r.stderr
            accepted = compatible and mode.startswith("gnu")
            assert (r.returncode == 0) == accepted, (case,mode,log)
            if accepted:
                assert "Wide integer constant truncated to 71 bits" in log, log
            elif case != "bad_suffix":
                assert "Integer constant overflow" in log, log
            else:
                assert "Bad integer constant suffix" in log, log
            total += 1
    print("%d actual KCPP/KPARSE diagnostic controls PASS" % total)


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="kcc-wide-gnu-v65t.", dir=tmp) as name:
        work = Path(name)
        for cpu in ("pdp6", "ka10", "ki10", "ks10"):
            for mode in ("gnu89", "gnu99", "c89", "c99"):
                for opt in ("-O", "-n"):
                    for case, literal, compatible in CASES:
                        src = work / "probe.c"
                        src.write_text("unsigned long long v = " + literal + ";\n")
                        r = subprocess.run([str(KCC), "-P"+mode, opt, "-x="+cpu,
                                            "-m=gas", "-S", "-o", "probe.s", "probe.c"],
                                           cwd=work, capture_output=True, text=True, timeout=30)
                        log = r.stdout + r.stderr
                        accepted = compatible and mode.startswith("gnu")
                        assert (r.returncode == 0) == accepted, (case,cpu,mode,opt,log)
                        if accepted:
                            assert "Wide integer constant truncated to 71 bits" in log, log
                        elif case != "bad_suffix":
                            assert "Integer constant overflow" in log, log
                        else:
                            assert "Bad integer constant suffix" in log, log
                        total += 1
        # The maximum valid 71-bit value must not be diagnosed.
        (work/"probe.c").write_text("unsigned long long v = 0x7fffffffffffffffffULL;\n")
        for mode in ("gnu99", "c99"):
            r = subprocess.run([str(KCC), "-P"+mode, "-x=pdp6", "-m=gas",
                                "-S", "-o", "probe.s", "probe.c"], cwd=work,
                               capture_output=True, text=True, timeout=30)
            assert r.returncode == 0 and "truncated" not in r.stderr, r.stderr
            total += 1
        print("%d GNU/strict literal diagnostic controls PASS" % total)
        check_split(work)

if __name__ == "__main__":
    main()
