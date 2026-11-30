#!/usr/bin/env python3
"""Run the resident linker with independent word-file fixtures on PDP-10 CPUs."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_dobj3_helpers_v65f import fixture_header

ROOT = Path(__file__).resolve().parents[1]
DAIMOS = Path(os.environ.get("DAIMOS_ROOT") or ROOT.parent / "DAIMOS").resolve()
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix="dobj3-native-v65f.", dir=TMP) as d:
    work = Path(d)
    (work / "dobj3-fixture-v65f.h").write_text(fixture_header(), encoding="ascii")
    includes = [work, DAIMOS / "userland/toolchain", DAIMOS / "userland/libc",
                PREFIX / "include"]
    includes += [DAIMOS / "system/kernel" / x for x in
                 ("boot", "core", "drivers", "fs", "mm", "modules", "proc", "storage")]
    for cpu in ("pdp6", "ka10", "ki10", "ks10"):
        for mode in ("opt", "noopt"):
            tag = cpu + "-" + mode
            assemblies = []
            for src in (DAIMOS / "userland/toolchain/dobj.c",
                        ROOT / "misc/tools/dobj3-native-word36-v65f.c"):
                asm = work / (tag + "-" + src.stem + ".s")
                cmd = [str(PREFIX / "bin/kcc"), "-Pgnu99", "-S", "-v=nostats",
                       "-x=" + cpu, "-m=gas"]
                if mode == "noopt":
                    cmd.append("-n")
                cmd += ["-I" + str(p) for p in includes]
                subprocess.run([*cmd, "-o", str(asm), str(src)], check=True,
                               timeout=60)
                assemblies.append(str(asm))
            subprocess.run([str(PREFIX / "bin/p10run"), "--machine", cpu,
                            "--mode", "deposit", "--exec-mode", "step",
                            "--step-limit", "30000000", "--timeout", "45",
                            "--workdir", str(work / tag), "--name", tag,
                            "--expect", "__test_exit=0",
                            str(ROOT / "misc/kcc-regression/semantic-crt0.s"),
                            *assemblies], check=True, timeout=60)
            print("PASS resident WORD36 linker:", tag, flush=True)
