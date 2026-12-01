#!/usr/bin/env python3
"""Check that the DAIMOS host personality cannot enable Unix-only code."""
import os
from pathlib import Path
import subprocess
import tempfile

SOURCE = Path(os.environ.get("KCC_SOURCE", str(Path.home() / "git/kcc")))
HOSTCC = os.environ.get("HOSTCC", "cc")
KCC = Path(os.environ.get("KCC_PROFILE_CC",
                          str(SOURCE / "build/kcc")))
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")

# Use the actual environment header, with the compiler's native macro
# present for the native profile. The host can still simulate DAIMOS
# without that macro and exercise the hosted phase-test spool.
PROBE = '''#include "c-env.h"
#if HOST_DAIMOS != EXPECT_DAIMOS
#error Wrong DAIMOS personality
#endif
#if HOST_UNIX != EXPECT_UNIX
#error Wrong Unix personality
#endif
#if KCC_INLINE_SPOOL_V66M != EXPECT_SPOOL
#error Wrong inline spool personality
#endif
int probe;
'''

def main():
    cases = (
        (["-DHOST_UNIX=1"], (0, 1, 1), True),
        (["-DHOST_DAIMOS=1"], (1, 0, 1), True),
        (["-DHOST_DAIMOS=1", "-D__COMPILER_KCC__=1"], (1, 0, 0), True),
        (["-DHOST_DAIMOS=1", "-DHOST_UNIX=0",
          "-D__COMPILER_KCC__=1"], (1, 0, 0), True),
        (["-DHOST_DAIMOS=1", "-DHOST_UNIX=1"], (1, 0, 0), False),
        (["-DHOST_DAIMOS=1", "-DHOST_UNIX=1",
          "-D__COMPILER_KCC__=1"], (1, 0, 0), False),
        (["-DHOST_UNIX=1", "-DKCC_PHASE_PARSE=1"], (0, 1, 0), True),
        (["-DHOST_DAIMOS=1", "-D__COMPILER_KCC__=1",
          "-DKCC_PHASE_PARSE=1"], (1, 0, 0), True),
    )
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-host-personality-v67e.",
                                     dir=TMP) as directory:
        probe = Path(directory) / "probe.c"
        probe.write_text(PROBE, encoding="ascii")
        for options, values, ok in cases:
            expected = ["-DEXPECT_%s=%d" % (name, value)
                        for name, value in zip(("DAIMOS", "UNIX", "SPOOL"), values)]
            result = subprocess.run([HOSTCC, "-E", "-I"+str(SOURCE.resolve()),
                                     *options, *expected, str(probe)],
                                    capture_output=True, timeout=30)
            assert (result.returncode == 0) == ok, (options, result.stderr)
            if not ok:
                assert b"HOST_DAIMOS and HOST_UNIX are mutually exclusive" in result.stderr
        # Also exercise KCC's real preprocessor, where __COMPILER_KCC__
        # is predefined, rather than only the host C preprocessor.
        probe.write_text(PROBE, encoding="ascii")
        compiler = KCC if KCC.is_file() else Path(os.environ["PDP10_PREFIX"]) / "bin/kcc"
        args = [str(compiler.resolve()), "-Pgnu99", "-S", "-x=pdp6",
                "-m=gas", "-DHOST_DAIMOS=1", "-DEXPECT_DAIMOS=1",
                "-DEXPECT_UNIX=0", "-DEXPECT_SPOOL=0",
                "-I"+str(SOURCE.resolve())+"/"]
        for extra, ok in (([], True), (["-DHOST_UNIX=1"], False)):
            result = subprocess.run([*args, *extra, "-o", str(probe.with_suffix(".s")),
                                     str(probe)], capture_output=True, timeout=30)
            assert (result.returncode == 0) == ok, (extra, result.stderr)
            if not ok:
                assert b"HOST_DAIMOS and HOST_UNIX are mutually exclusive" in result.stderr
    print("PASS: six valid host personalities, two contradictory selections, "
          "and two real KCC native-profile checks")


if __name__ == "__main__":
    main()
