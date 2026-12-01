#!/usr/bin/env python3
"""Verify canonical shared archive build and two-view installation."""
import os
from pathlib import Path
import subprocess
import tempfile

PREFIX = Path(os.environ["PDP10_PREFIX"])
SOURCE = Path(os.environ.get("P10_FREESTANDING_KCC_ROOT",
                             Path.home() / "git/kcc")) / "runtime/libc"
NAMES = ("libp10c-v2.a", "libp10ctype-c-locale-v1.a",
         "libp10fp36-pdp6-v1.a", "libp10fp36-signed-df-pdp6-v1.a",
         "libp10heap-arena-v1.a")


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, P10_CORE_KCC=str(PREFIX / "bin/kcc"),
               P10_CORE_GCC=str(PREFIX / "bin/pdp10-dec-none-gcc"),
               PDP10_DAS=str(PREFIX / "bin/das"),
               PDP10_DARC=str(PREFIX / "bin/darc"))
    with tempfile.TemporaryDirectory(prefix="p10-common-install-test-v3.",
                                     dir=tmp) as path:
        root = Path(path)
        stage = root / "stage"
        split = root / "split"
        build = ["sh", str(SOURCE / "build-core-v3.sh")]
        for args in ((stage, "all"), (split, "core"), (split, "heap")):
            subprocess.run([*build, *map(str, args)], env=env, check=True)
        for name in NAMES:
            assert (stage / name).read_bytes() == (split / name).read_bytes(), name
        kcc = root / "kcc"
        gcc = root / "gcc"
        kcc.mkdir()
        gcc.mkdir()
        stale = kcc / NAMES[0]
        stale.write_bytes(b"stale compiler archive")
        backup = root / "hardlink-backup"
        os.link(stale, backup)
        for dest in (kcc, gcc):
            (dest / "libp10stdio-v3.a").write_bytes(b"ABI-specific")
        install = ["sh", str(SOURCE / "install-core-v3.sh"),
                   str(stage), str(kcc), str(gcc)]
        subprocess.run(install, env=env, check=True)
        for dest, installed in (
                (kcc, PREFIX / "lib/kcc/freestanding"),
                (gcc, PREFIX / "lib/gcc-lib/pdp10-dec-none/3.2/freestanding")):
            for name in NAMES:
                assert (stage / name).read_bytes() == (dest / name).read_bytes()
                assert (stage / name).read_bytes() == (installed / name).read_bytes(), name
            assert (dest / "libp10stdio-v3.a").read_bytes() == b"ABI-specific"
        assert backup.read_bytes() == b"stale compiler archive"
        # A missing late member must not permit partial installation.
        (stage / NAMES[-1]).unlink()
        (kcc / NAMES[0]).write_bytes(b"untouched")
        assert subprocess.run(install, env=env).returncode != 0
        assert (kcc / NAMES[0]).read_bytes() == b"untouched"
    print("PASS: common/split builds, five installed archives, two views, "
          "hardlink protection, ABI isolation and missing-member rejection")


if __name__ == "__main__":
    main()
