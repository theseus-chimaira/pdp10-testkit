#!/usr/bin/env python3
"""Check the GCC Makefile entry points and installation-only privilege dispatch."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(os.environ.get("PDP10_REPO_ROOT", Path.home() / "git"))
GCC = ROOT / "pdp10-gcc"
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")


def main():
    make = "gmake" if sys.platform.startswith("openbsd") else "make"
    assert (GCC / "Makefile").is_file()
    assert not (GCC / "build.sh").exists()
    assert not (GCC / "install-priv.sh").exists()
    subprocess.run([make, "-C", str(GCC), "help"], check=True)
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gcc-make-test.", dir=TMP) as directory:
        work = Path(directory)
        prefix, build = work / "prefix", work / "build"
        subprocess.run([make, "-n", "-C", str(GCC), "REGEN=no",
                        "BUILD_DIR=" + str(build), "PDP10_PREFIX=" + str(prefix),
                        "PREFIX=" + str(prefix), "install"],
                       stdout=subprocess.DEVNULL, check=True)
        assert not build.exists() and not prefix.exists()
        src = work / "stage"
        (src / "bin").mkdir(parents=True)
        binary = src / "bin/sample"
        binary.write_bytes(b"first")
        binary.chmod(0o755)
        (src / "bin/alias").symlink_to("sample")
        cmd = [sys.executable, str(GCC / "install-tree.py"), "publish",
               str(src), str(prefix)]
        env = dict(os.environ, PDP10_INSTALL_PRIV="never",
                   DOAS="nonexistent-doas", SUDO="nonexistent-sudo")
        subprocess.run(cmd, env=env, check=True)
        assert (prefix / "bin/alias").is_symlink()
        assert (prefix / "bin/alias").read_bytes() == b"first"
        assert os.access(prefix / "bin/sample", os.X_OK)
        # Publication replaces the destination inode, not any hardlinks.
        old = work / "old"
        os.link(prefix / "bin/sample", old)
        binary.write_bytes(b"second")
        subprocess.run(cmd, env=env, check=True)
        assert old.read_bytes() == b"first"
        assert (prefix / "bin/sample").read_bytes() == b"second"
        if os.geteuid() != 0:
            provider, calls = work / "sudo", work / "calls"
            provider.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$TEST_CALLS"\n'
                                '[ "$1" != -n ] || shift\nexec "$@"\n')
            provider.chmod(0o755)
            env.update(SUDO=str(provider), TEST_CALLS=str(calls),
                       PDP10_INSTALL_PRIV="auto")
            subprocess.run(cmd, env=env, check=True)
            assert not calls.exists()
            env["PDP10_INSTALL_PRIV"] = "always"
            subprocess.run(cmd, env=env, check=True)
            assert "-n true" in calls.read_text()
            assert "install-tree.py install" in calls.read_text()
            blocked = work / "blocked"
            blocked.mkdir(mode=0o555)
            shutil.rmtree(prefix / "bin")
            (prefix / "bin").symlink_to(blocked)
            try:
                env["PDP10_INSTALL_PRIV"] = "never"
                assert subprocess.run(cmd, env=env).returncode != 0
                assert not (blocked / "sample").exists()
            finally:
                blocked.chmod(0o755)
    print("PASS GCC Makefile dry-run and atomic publication policy")


if __name__ == "__main__":
    main()
