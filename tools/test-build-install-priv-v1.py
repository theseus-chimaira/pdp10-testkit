#!/usr/bin/env python3
"""Check all standalone copies and installation-only privilege dispatch."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(os.environ.get("PDP10_REPO_ROOT", Path.home() / "git"))
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
REPOS = ("DAIMOS", "daimos-testkit", "daimos-tools", "das", "kcc",
         "klh10", "kx10", "pcjs", "pdp10-doc", "pdp10-gcc",
         "pdp10-js", "pdp10-testkit", "pdp6", "sims", "ts10")


def check_makefile_targets(repo, targets):
    """Query the GNU make database without executing build recipes."""
    assert not (repo / "build.sh").exists(), repo.name
    assert not (repo / "install-priv.sh").exists(), repo.name
    make = "gmake" if os.uname().sysname == "OpenBSD" else "make"
    result = subprocess.run([make, "-qp", "-C", str(repo), "install"],
                            stdout=subprocess.PIPE, text=True)
    assert result.returncode in (0, 1), repo.name
    for target in targets:
        assert any(line.startswith(target + ":")
                   for line in result.stdout.splitlines()), (repo.name, target)
    print("PASS: Makefile entry points:", repo.name)


def main():
    helper = ROOT / "daimos-tools/install-priv.sh"
    for name in REPOS:
        repo = ROOT / name
        if name == "pdp10-gcc":
            check_makefile_targets(repo, ("build", "all", "install",
                                          "configure", "regen", "regen-all",
                                          "help"))
            continue
        if name == "ts10":
            # TS10 owns build and installation in its root Makefile.
            assert not (repo / "build.sh").exists(), name
            assert not (repo / "install-priv.sh").exists(), name
            for target in ("build", "all", "install", "clean"):
                subprocess.run(["make", "-n", "-C", str(repo), target],
                               stdout=subprocess.DEVNULL, check=True)
            print("PASS: TS10 Makefile entry points")
            continue
        # Older standalone emulator builders still have inline helpers;
        # they require their own consolidation, not a fictitious file.
        copy = repo / helper.name
        if name not in ("pcjs", "pdp6", "sims"):
            assert copy.read_bytes() == helper.read_bytes(), name
        else:
            print("NOT COVERED by shared helper check (inline builder):", name)
        subprocess.run(["sh", "-n", str(repo / "build.sh")], check=True)
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="build-install-priv-v1.",
                                     dir=TMP) as tmp:
        work = Path(tmp)
        prefix = work / "prefix"
        env = dict(os.environ, PDP10_PREFIX=str(prefix),
                   PDP10_INSTALL_PRIV="auto", DOAS="no-such-doas-v1",
                   SUDO="no-such-sudo-v1")
        cmd = ["sh", "-eu", "-c",
               '. "$1"; p10_install_bin "$2" sample-v1',
               "sh", str(helper), "/bin/true"]
        subprocess.run(cmd, env=env, check=True)
        assert (prefix / "bin/sample-v1").is_file()
        # This test does not require sudo configuration. A controlled
        # wrapper records the dispatch and executes without elevation.
        if os.getuid() != 0:
            marker = work / "calls"
            provider = work / "mock-sudo-v1"
            provider.write_text('#!/bin/sh\n'
                                'echo "$*" >> "$TEST_PRIV_CALLS"\n'
                                '[ "$1" != -n ] || shift\n'
                                'exec "$@"\n')
            provider.chmod(0o755)
            env.update(SUDO=str(provider), TEST_PRIV_CALLS=str(marker),
                       PDP10_INSTALL_PRIV="always")
            subprocess.run(cmd, env=env, check=True)
            calls = marker.read_text()
            assert "-n true" in calls and "sh -eu -c" in calls
            # Auto on a writable prefix must not call the provider.
            marker.unlink()
            env["PDP10_INSTALL_PRIV"] = "auto"
            subprocess.run(cmd, env=env, check=True)
            assert not marker.exists()
            # A directory symlink can point to an unwritable destination.
            blocked = work / "blocked"
            blocked.mkdir(mode=0o555)
            (prefix / "bin").rename(prefix / "saved-bin")
            (prefix / "bin").symlink_to(blocked)
            try:
                env["PDP10_INSTALL_PRIV"] = "never"
                assert subprocess.run(cmd, env=env).returncode != 0
                assert not (blocked / "sample-v1").exists()
            finally:
                blocked.chmod(0o755)
    print("PASS: helper copies, builder entry points, writable/forced dispatch, "
          "sudo fallback and denied symlink destination")


if __name__ == "__main__":
    main()
