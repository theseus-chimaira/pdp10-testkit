#!/usr/bin/env python3
"""Check direct GCC stdio scripts never link generic OS/DAIMOS libc.

The real (unmodified) GCC formatter and compiler libp10c archives are
linked in focused --require-cross mode.  This is not a full CPU sweep.
"""

import argparse
import csv
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from compiler_stdlib_prefix import archive_path, prepare_shared

FILES = (
    "misc/compat/test-gcc-p10stdio-buffer.sh",
    "misc/compat/test-gcc-p10stdio-integer.sh",
)
def check_source(text, profile):
    """Reject reintroduction of the generic archive in direct scripts."""
    content = text.splitlines()
    active = "\n".join(line for line in content
                       if line.strip() and not line.lstrip().startswith("#"))
    required = (
        'libdir="$PDP10_PREFIX/lib/gcc-lib/pdp10-dec-none/3.2/freestanding"',
        'compiler_libc="$libdir/libp10c.a"',
        'from compiler_stdlib_prefix import prepare_script_prefix',
        'print(prepare_script_prefix(os.environ["P10TK_STDIO_RUNTIME_OUT"],',
        'os.environ["PDP10_PREFIX"], "gcc"))',
        '"$libdir/libp10stdio-%s.a" "$compiler_libc"' % profile,
        '"$libdir/p10stdio-format-%s.s"' % profile,
        '"$compiler_libc"',
        '"$PDP10_PREFIX/bin/dlink"',
        '"$P10RUN"',
    )
    for clause in required:
        if clause not in active:
            raise ValueError("missing compiler-only GCC stdio contract: " + clause)
    if (re.search(r"\$\{?PDP10_PREFIX\}?/lib/libc\.a", active) or
            "daimos-libc" in active or
            active.count('"$compiler_libc"') != 2 or
            active.count('PDP10_PREFIX="$compiler_prefix" "$P10RUN"') != 2 or
            active.count('compiler_libc="$libdir/libp10c.a"') != 1):
        raise ValueError("direct GCC stdio script selects a noncompiler libc")


def installed():
    prefix = Path(os.environ["PDP10_PREFIX"]).resolve()
    library = archive_path(prefix, "gcc")
    libdir = prefix / "lib/gcc-lib/pdp10-dec-none/3.2/freestanding"
    for profile in ("buffer", "integer"):
        for name in ("libp10stdio-%s.a" % profile,
                     "p10stdio-format-%s.s" % profile):
            if not (libdir / name).is_file():
                raise ValueError("missing installed compiler formatter: " + name)
    if library == prefix / "lib/libc.a":
        raise ValueError("generic libc must not be selected")
    return prefix, library, libdir


def cross_link(prefix, library, libdir):
    """Run one archive extraction per formatter version, no CPUs swept."""
    binpath = prefix / "bin"
    gcc = binpath / "pdp10-dec-none-gcc"
    das = binpath / "das"
    dlink = binpath / "dlink"
    libgcc = subprocess.check_output(
        [str(gcc), "-march=pdp6", "-print-libgcc-file-name"], text=True).strip()
    if not Path(libgcc).is_file():
        raise ValueError("canonical GCC libgcc archive unavailable")
    temp_root = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    temp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10tk-gcc-stdio-archive-v1-",
                                     dir=temp_root) as path:
        work = Path(path)
        def run(*args):
            subprocess.run([str(x) for x in args], cwd=ROOT, check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        c_file = ROOT / "misc/compat/gcc-p10stdio-memory-v1.c"
        assembly = work / "client.s"
        run(gcc, "-std=c89", "-ffreestanding", "-fno-builtin",
            "-march=pdp6", "-O0", "-S", c_file, "-o", assembly)
        pieces = []
        for name, source in (("client", assembly),
                             ("crt0", ROOT / "support/crt0-upstream-v1.s"),
                             ("exit", ROOT / "support/exit-v1.s"),
                             ("abort", ROOT / "support/abort-v1.s")):
            dest = work / (name + ".dobj")
            run(das, "-F", "-C", "-O", dest, source)
            pieces.append(dest)
        for profile in ("buffer", "integer"):
            name = "p10tk-gcc-stdio-compiler-%s" % profile
            mapping = work / (name + ".map")
            run(dlink, "-b", "01000", "-o", work / (name + ".dxr"),
                "-M", mapping, *pieces,
                libdir / ("libp10stdio-%s.a" % profile),
                library, libgcc)
            contents = mapping.read_text(encoding="ascii")
            for symbol in ("sprintf", "vsprintf", "snprintf", "vsnprintf"):
                if len(re.findall(r"^" + symbol + r"\s+[0-7]+\s*$",
                                  contents, re.M)) != 1:
                    raise ValueError("compiler stdio archive did not own " + symbol)
            print("PASS: GCC stdio %s archive extracted with compiler libc" %
                  profile)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-cross", action="store_true")
    args = parser.parse_args()
    with (ROOT / "SPECIAL_TESTS.tsv").open(encoding="ascii", newline="") as f:
        registrations = list(csv.DictReader(f, delimiter="\t"))
    for profile, filename in zip(("buffer", "integer"), FILES):
        match = [row for row in registrations if row["path"] == filename]
        if (len(match) != 1 or match[0]["group"] != "compat" or
                match[0]["enabled"] != "yes"):
            raise ValueError("GCC stdio script not registered in compat")
        text = (ROOT / filename).read_text(encoding="ascii")
        check_source(text, profile)

    # The controls mutate the actual script text and must be rejected.
    count = 0
    for profile, filename in zip(("buffer", "integer"), FILES):
        original = (ROOT / filename).read_text(encoding="ascii")
        changes = (
            original.replace('compiler_libc="$libdir/libp10c.a"',
                             'compiler_libc="$PDP10_PREFIX/lib/libc.a"'),
            original.replace('"$libdir/libp10stdio-%s.a" "$compiler_libc"' %
                             profile,
                             '"$libdir/libp10stdio-%s.a" '
                             '"$PDP10_PREFIX/lib/libc.a"' % profile),
            original.replace('            "$compiler_libc" \\\n', ''),
            original.replace('"$libdir/p10stdio-format-%s.s"' % profile,
                             '"$libdir/p10stdio-format-invalid.s"'),
            original.replace('PDP10_PREFIX="$compiler_prefix" "$P10RUN"',
                             '"$P10RUN"'),
            original.replace('os.environ["PDP10_PREFIX"], "gcc"))',
                             'os.environ["PDP10_PREFIX"], "kcc"))'),
        )
        for changed in changes:
            if changed == original:
                raise AssertionError("inactive stdio mutation")
            try:
                check_source(changed, profile)
            except ValueError:
                count += 1
            else:
                raise AssertionError("bad compiler stdio provider accepted")
    if args.require_cross:
        prefix, library, libdir = installed()
        cross_link(prefix, library, libdir)
    print("PASS: direct GCC stdio scripts select compiler C library "
          "(2 registered scripts, %d negative controls)"
          % count)


if __name__ == "__main__":
    main()
