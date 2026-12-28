#!/usr/bin/env python3
"""Exercise explicit mode selection and adversarial mutations of all contracts."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import sys
from kcc_assembly_checks import failures, FUNCTION
from kcc_noopt_policy_v66g import RULES

ROOT = Path(__file__).resolve().parents[1]


def verify(directory):
    seen = set()
    count = 0
    for status in sorted(directory.glob("cells/*/status")):
        row = dict(line.split("=", 1) for line in status.read_text().splitlines()
                   if "=" in line and not line.startswith("#"))
        stem = Path(row["test"]).stem
        if not row["profile"].endswith("-noopt") or stem not in RULES or stem in seen:
            continue
        assert row["status"] == "pass", row
        seen.add(stem)
        asm = Path(row["asm"]).read_text()
        name = "legacy-noopt-v66g/" + stem
        machine = row["machine"]
        assert not failures(name, asm, machine, "noopt"), stem
        for mode in (None, "opt"):
            assert failures(name, asm, machine, mode), (stem, mode)
            count += 1
        for fn, pattern in RULES[stem]:
            lines = asm.splitlines()
            active = False
            removed = 0
            edited = []
            regex = re.compile(r"^\s*(?:%[A-Za-z0-9]+:\s*)?" + pattern, re.I)
            for line in lines:
                match = FUNCTION.match(line)
                if match:
                    active = match.group(1) == fn
                if active and regex.search(line):
                    removed += 1
                    continue
                edited.append(line)
            assert removed, (stem, fn, pattern)
            assert failures(name, "\n".join(edited), machine, "noopt"), (stem, fn, pattern)
            count += 1
    # Verify the two corrected lowering contracts independently, in both modes.
    for stem, check, edits in (
        ("gnu-packed-internal-stream-shape-1", "gnu-packed-internal-stream",
         [(r"(?im)^\s*idpb\s+.*$", ""),
          (r"POINT 9,\$s,8", "POINT 9,$b,8"),
          (r"(?im)^\s*andi\s+16,0760$", ""),
          (r"(?im)^\s*andi\s+16,077$", "")]),
        ("adjbp-helper-shared-scratch", "adjbp-shared-scratch-v66g",
         [(r"(?im)^\s*movem\s+13,-2\(17\)$", ""),
          (r"(?im)^\s*(?:%[A-Za-z0-9]+:\s*)?move\s+14,-1\(17\)$", ""),
          (r"(?im)^\s*sub\s+17,\[3,,3\]$", ""),
          (r"(?im)^\s*pushj\s+17,%ADJBPH$", "")])):
        modes = set()
        for status in sorted(directory.glob("cells/*/status")):
            row = dict(line.split("=", 1) for line in status.read_text().splitlines()
                       if "=" in line and not line.startswith("#"))
            if Path(row["test"]).stem != stem:
                continue
            mode = row["profile"].split("-")[-1]
            if mode in modes:
                continue
            modes.add(mode)
            asm = Path(row["asm"]).read_text()
            assert not failures(check, asm, row["machine"], mode)
            for pattern, replacement in edits:
                mutated, n = re.subn(pattern, replacement, asm, count=1)
                assert n and failures(check, mutated, row["machine"], mode), (stem, pattern)
                count += 1
        assert modes == {"opt", "noopt"}, stem
    assert seen == set(RULES), set(RULES) - seen
    print("%d source contracts, %d rejected mutations/mode mismatches" % (len(seen)+2, count))


def main():
    if len(sys.argv) == 2:
        verify(Path(sys.argv[1]))
        return
    tmp = Path(os.environ.get("TMPDIR", str(Path.home() / "tmp")))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-policy-modes-v66g.", dir=tmp) as path:
        work = Path(path)
        sources = work / "sources.txt"
        sources.write_text("".join("tests/codegen/kcc-ported/" + name + ".c\n"
                                   for name in sorted(set(RULES) | {"gnu-packed-internal-stream-shape-1", "adjbp-helper-shared-scratch"})))
        subprocess.run(["sh", str(ROOT / "run-tests.sh"), '--emulator', 'simh', "--compiler", "kcc",
                        "--kind", "codegen", "--source-file", str(sources),
                        "--out-dir", str(work / "replay"), "-j", "8"], cwd=ROOT, check=True)
        verify(work / "replay")


if __name__ == "__main__":
    main()
