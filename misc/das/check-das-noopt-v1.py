#!/usr/bin/env python3
"""Check exact instruction, relocation and label output against pre-removal DAS."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
DAS = Path(os.environ["DAS_ROOT"]).resolve() / "das"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    count = 0
    with tempfile.TemporaryDirectory(prefix="das-noopt-v1-") as work:
        out = Path(work) / "output"
        labels = Path(work) / "labels"
        for row in (ROOT / "das-noopt-oracle-v1.tsv").read_text().splitlines():
            if row.startswith("#"):
                continue
            name, fmt, output_hash, label_hash = row.split("\t")
            modes = ([], ["-F"], ["-P"], ["-P", "-F"]) if fmt == "DXR" else (
                ["-C"], ["-C", "-F"])
            for flags in modes:
                subprocess.run([str(DAS), "-A", *flags, "-L", str(labels),
                                "-O", str(out), str(ROOT / name)], check=True)
                if (digest(out), digest(labels)) != (output_hash, label_hash):
                    raise SystemExit("DAS changed source layout: %s %s %s" %
                                     (name, fmt, flags))
                count += 1
    print("DAS exact unoptimized instruction/relocation/label checks: %d PASS" % count)


if __name__ == "__main__":
    main()
