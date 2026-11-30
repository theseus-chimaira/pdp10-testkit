#!/usr/bin/env python3
"""Exercise real KGEN overflow continuations and KOPT window/barrier semantics."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

from importlib.machinery import SourceFileLoader

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"
GEN = SourceFileLoader("gen_v65k", str(ROOT / "tools/test-kcc-finalizer-v65k.py")).load_module()
OPT = SourceFileLoader("opt_v65j", str(ROOT / "tools/test-kcc-finalized-block-v65j.py")).load_module()


def records(data):
    assert data[:7] == b"KPCODED" and int.from_bytes(data[7:12], "big") >= 23
    pos = 37
    while pos < len(data):
        kind = int.from_bytes(data[pos:pos+5], "big")
        n = int.from_bytes(data[pos+5:pos+10], "big")
        end = pos + 10 + n*5
        assert end <= len(data)
        yield pos, end, kind, n
        pos = end
    assert pos == len(data)


def main():
    source = Path(os.environ.get("KCC_SOURCE", Path.home() / "git/kcc")).resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    cc = os.environ.get("HOSTCC", "cc")
    p10run = Path(os.environ["PDP10_PREFIX"]) / "bin/p10run"
    flags = [cc, "-std=c99", "-funsigned-char", "-DHOST_DAIMOS=1",
             "-DHOST_UNIX=0", "-I" + str(source)]
    with tempfile.TemporaryDirectory(prefix="kcc-continuation-v65l.", dir=tmp) as name:
        work = Path(name)
        opt = work / "kopt"
        subprocess.run(flags + ["-O2", "-DKCC_PHASE_OPT=1", "-DMAXCODE=16",
                       *[str(source / s) for s in OPT.SOURCES],
                       str(FIX / "host-daimos-path-v1.c"), "-o", str(opt)], check=True)
        reference = None
        for ring in (64, 16):
            gen = work / ("gen-%d" % ring)
            driver = work / "driver.o"
            gflags = flags + ["-DKCC_PHASE_GEN=1", "-DMAXCODE=%d" % ring]
            subprocess.run(gflags + ["-O2", "-Dmain=kcc_unused_main", "-c",
                           str(source / "cc.c"), "-o", str(driver)], check=True)
            subprocess.run(gflags + ["-O0", str(FIX / "kcc-continuation-v65l.c"),
                           str(FIX / "kcc-finalizer-ring-v65k.c"), str(driver),
                           *[str(source / (s + ".c")) for s in GEN.SOURCES],
                           str(FIX / "host-daimos-path-v1.c"), "-o", str(gen)], check=True)
            kp = work / ("stream-%d.kp" % ring)
            asm = work / ("stream-%d.s" % ring)
            subprocess.run([str(gen), str(kp)], check=True, timeout=30)
            data = kp.read_bytes()
            recs = list(records(data))
            starts = [r for r in recs if r[2] == 29]
            assert len(starts) == (2 if ring == 16 else 1), starts
            blocks = []
            active = None
            for start, end, kind, n in recs:
                if kind in (5, 29):
                    assert active is None and n == 0
                    active = [kind, 0]
                elif kind == 7:
                    assert active is not None and n == 0
                    blocks.append(tuple(active))
                    active = None
                elif kind == 6:
                    assert active is not None
                    active[1] += 1
                    # The stale-symbol NOP must be canonical, not serialized
                    # using a dangling producer address.
                    if data[start+15:start+20] == b"\0"*5:
                        assert data[start+10:end] == b"\0"*(n*5)
                else:
                    assert active is None, (kind, active)
            expected = [(29, 520), (5, 1), (5, 1)]
            if ring == 16:
                expected.append((29, 14))
            assert active is None and blocks == expected, blocks
            subprocess.run([str(opt), str(kp), "-o", str(asm)], check=True)
            output = asm.read_text()
            masks = [int(x, 8) for x in re.findall(r"(?im)^\s*tlz\s+1,([0-7]+)\s*$", output)]
            # v26 retains six real instructions across capacity drains.
            # The 0100 pair now merges across the old 511/512 cut, but
            # skipped 020 and explicit-flush 0200 pairs must still remain.
            expected_masks = ([1, 2, 4, 8, 16, 16, 32, 64, 128, 128]
                              if int.from_bytes(data[7:12], "big") >= 26 else
                              [1, 2, 4, 8, 16, 16, 32, 64, 64, 128, 128])
            assert masks == expected_masks, (ring, masks)
            if reference is not None:
                assert output == reference
            reference = output
            subprocess.run([str(p10run), "--machine", "pdp6", "--mode", "deposit",
                            "--start", "1000", "--exec-mode", "step", "--step-limit", "18000000",
                            "--timeout", "30", "--workdir", str(work / ("run-%d" % ring)),
                            "--name", "probe", "--expect", "__test_exit=0",
                            str(FIX / "semantic-crt0.s"), str(asm)], check=True, timeout=45)
            pos, stop, _, _ = starts[0]
            # Nested start, payload, old version, no terminal flush, and a
            # non-PCODE output record inside an open streaming region.
            finish = next(r for r in recs if r[2] == 7 and r[0] > pos)
            malformed = [data[:stop] + OPT.record(29) + data[stop:],
                         data[:pos] + OPT.record(29, [1]) + data[stop:],
                         data[:7] + (int.from_bytes(data[7:12], "big")-1).to_bytes(5, "big") + data[12:],
                         data[:finish[0]] + data[finish[1]:],
                         data[:stop] + OPT.record(19, [0]) + data[stop:]]
            for j, bad in enumerate(malformed):
                f = work / ("bad-%d.kp" % j)
                f.write_bytes(bad)
                proc = subprocess.run([str(opt), str(f), "-o", str(work / "bad.s")],
                                      capture_output=True, timeout=30)
                assert proc.returncode != 0, (ring, j)
            print("PASS ring %d: continuation, hard/empty barriers, execution, five rejections" % ring, flush=True)


if __name__ == "__main__":
    main()
