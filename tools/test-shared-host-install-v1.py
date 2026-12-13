#!/usr/bin/env python3
"""Verify the standalone and integrated host tool installation owners."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

HOME = Path.home()
DAIMOS = Path(os.environ.get("DAIMOS_REPO", HOME / "git/DAIMOS"))
TOOLS = Path(os.environ.get("PDP10_TOOLS_REPO", HOME / "git/daimos-tools"))
# Some historical callers point PDP10_TOOLS_REPO at DAIMOS/tools/host.
if not (TOOLS / "p10run-js-v1.cjs").is_file():
    TOOLS = HOME / "git/daimos-tools"
TMP = Path(os.environ.get("TMPDIR") or HOME / "tmp")


def run(*args):
    subprocess.run(list(map(str, args)), check=True, timeout=120)


def digest(prefix, names):
    return {name: hashlib.sha256((prefix / name).read_bytes()).digest()
            for name in names}


def version(prefix):
    return subprocess.check_output(
        [str(prefix / "bin/p10run"), "--version"], text=True).strip()


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="shared-host-install-v1.",
                                     dir=TMP) as path:
        root = Path(path)
        prefix = root / "prefix"
        integrated = ["make", "-C", DAIMOS / "tools/host",
                      "BUILD_ROOT=" + str(root / "build"),
                      "PDP10_PREFIX=" + str(prefix)]
        standalone = ["make", "-C", TOOLS,
                      "PDP10_PREFIX=" + str(prefix)]
        shared = ("bin/dlink", "bin/darc", "bin/pdp10-objdump",
                  "include/tsfs-format.h")
        private = ("bin/p10run", "bin/d6lz", "bin/p10run-js-v1")
        marker = prefix / "share/daimos/p10run-bootstrap-owner-v2.txt"
        run(*integrated, "-j2", "install")
        assert marker.is_file()
        bootstrap_version = version(prefix)
        assert bootstrap_version.startswith("p10run-backend-")
        expected = digest(prefix, shared)
        run(*standalone, "install")
        assert version(prefix) == bootstrap_version
        assert not marker.exists()
        assert digest(prefix, shared) == expected
        expected_private = digest(prefix, private)
        run(*integrated, "install")
        assert digest(prefix, private) == expected_private
        run(*standalone, "uninstall")
        assert digest(prefix, shared) == expected
        assert all(not (prefix / name).exists() for name in private)
        run(*integrated, "uninstall")
        assert not (prefix / "share/daimos/host-tools-owner-v1.txt").exists()
    print("PASS: standalone fallback, owner transfer, reinstall and uninstall")


if __name__ == "__main__":
    main()
