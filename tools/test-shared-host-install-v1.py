#!/usr/bin/env python3
"""Verify mandatory daimos-tools installation and exclusive host tool ownership."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

HOME = Path.home()
DAIMOS = Path(os.environ.get("DAIMOS_REPO", HOME / "git/DAIMOS"))
TOOLS = Path(os.environ.get("PDP10_TOOLS_REPO", HOME / "git/daimos-tools"))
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
                  "bin/d6block", "bin/img2dpic", "bin/p10run",
                  "bin/d6lz", "bin/p10run-js", "bin/sixmd-check",
                  "include/tsfs-format.h", "include/pdp10-sixbit.h",
                  "share/daimos-tools/libhelp/sixmd-desc.c",
                  "share/daimos-tools/libhelp/sixmd-desc.h",
                  "share/daimos-tools/libhelp/sixmd-bundle.h")
        private = ("bin/mkauxstore", "bin/mkdtfs", "bin/csix")
        missing = subprocess.run(list(map(str, integrated + ["install"])),
                                 capture_output=True, text=True, timeout=120)
        assert missing.returncode != 0
        assert "Install daimos-tools first" in missing.stderr
        assert all(not (prefix / name).exists() for name in shared + private)
        markers = [prefix / "share/daimos" / name for name in
                   ("p10run-bootstrap-owner.txt", "host-tools-owner.txt",
                    "host-tools-owner-v1.txt")]
        markers[0].parent.mkdir(parents=True)
        for marker in markers:
            marker.write_text("obsolete")
        run(*standalone, "install")
        assert version(prefix).startswith("p10run-backend-")
        assert not any(marker.exists() for marker in markers)
        expected = digest(prefix, shared)
        run(*integrated, "install")
        assert digest(prefix, shared) == expected
        expected_private = digest(prefix, private)
        run(*standalone, "install")
        assert digest(prefix, private) == expected_private
        assert digest(prefix, shared) == expected
        run(*integrated, "uninstall")
        assert digest(prefix, shared) == expected
        assert all(not (prefix / name).exists() for name in private)
        run(*integrated, "install")
        run(*standalone, "uninstall")
        assert all(not (prefix / name).exists() for name in shared)
        assert digest(prefix, private) == expected_private
        run(*integrated, "uninstall")
        assert all(not (prefix / name).exists() for name in private)
    print("PASS: prerequisite refusal, exclusive owners, reinstall and uninstall")


if __name__ == "__main__":
    main()
