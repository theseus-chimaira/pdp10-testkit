#!/usr/bin/env python3
"""Exercise the real KOPT reader independently of the producer ring."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"
SOURCES = "cckopt.c cckpread.c ccout.c ccoututil.c ccdata.c ccerr.c ccasmb.c".split()


def record(kind, words=()):
    return b"".join(int(x).to_bytes(5, "big") for x in (kind, len(words), *words))


def main():
    source = Path(os.environ.get("KCC_SOURCE", Path.home() / "git/kcc")).resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    cc = os.environ.get("HOSTCC", "cc")
    with tempfile.TemporaryDirectory(prefix="kcc-finalized-block-v65j.", dir=tmp) as name:
        work = Path(name)
        flags = [cc, "-std=c99", "-O2", "-funsigned-char", "-DHOST_DAIMOS=1",
                 "-DHOST_UNIX=0", "-I" + str(source)]
        writer = work / "writer"
        subprocess.run(flags + [str(FIX / "kcc-finalized-block-v65j.c"),
                       str(source / "cckpwrite.c"), "-o", str(writer)], check=True)
        streams = {}
        for size in (2, 64, 65, 129, 256, 257):
            path = work / ("block-%d.kp" % size)
            subprocess.run([str(writer), str(path), str(size)], check=True)
            streams[size] = path
        data = streams[256].read_bytes()
        begin = data.index(record(5), 37)
        end = begin + len(record(5)) + 256 * len(record(6, [0] * 17))
        assert data[end:end+10] == record(7)
        malformed = [data[:begin] + record(7) + data[begin:],
                     data[:begin] + record(5) + data[begin:],
                     data[:end] + data[end+10:],
                     data[:end] + record(19, [0]) + data[end:],
                     data[:begin] + record(5, [1]) + data[begin+10:]]
        bad_paths = [streams[257]]
        for i, bad in enumerate(malformed):
            path = work / ("bad-%d.kp" % i)
            path.write_bytes(bad)
            bad_paths.append(path)
        expected = {2: [1], 64: [1, 2], 65: [1, 2],
                    129: [1, 2, 5, 5, 3], 256: [1, 2, 5, 5, 3, 4]}
        reference = {}
        for ring in (16, 64, 256):
            opt = work / ("kopt-%d" % ring)
            subprocess.run(flags + ["-DKCC_PHASE_OPT=1", "-DMAXCODE=%d" % ring,
                           *[str(source / s) for s in SOURCES],
                           str(FIX / "host-daimos-path-v1.c"), "-o", str(opt)], check=True)
            for size, masks in expected.items():
                asm = work / "out.s"
                subprocess.run([str(opt), str(streams[size]), "-o", str(asm)], check=True)
                output = asm.read_text()
                actual = [int(x, 8) for x in re.findall(r"(?im)^\s*tlz\s+1,([0-7]+)\s*$", output)]
                assert actual == masks, (ring, size, actual, output)
                if size in reference:
                    assert output == reference[size], (ring, size)
                reference[size] = output
            for bad in bad_paths:
                r = subprocess.run([str(opt), str(bad), "-o", str(work / "bad.s")],
                                   capture_output=True, timeout=30)
                assert r.returncode != 0, (ring, bad)
            print("PASS ring %d: five valid blocks, six malformed streams" % ring, flush=True)


if __name__ == "__main__":
    main()
