"""Shared Icarus build and execution for KS10 module regressions."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import tempfile


@contextmanager
def workspace(prefix):
    """Use the configured temporary root, cleaning only this test's files."""
    root = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=prefix + ".", dir=root) as path:
        yield Path(path)


def run_bench(args, directory, bench, modules, simulator_args=()):
    """Compile the supplied bench and run it; return checked simulator output."""
    source = directory / "tb.sv"
    executable = directory / "tb.vvp"
    source.write_text(bench, encoding="ascii")
    compiler_lib = ["-B", str(args.ivl_lib)] if args.ivl_lib else []
    subprocess.run([args.iverilog, *compiler_lib, "-g2012", "-Wall", "-s", "tb",
                    "-o", str(executable), *map(str, modules), str(source)],
                   check=True)
    simulator_lib = ["-M", str(args.ivl_lib)] if args.ivl_lib else []
    result = subprocess.run([args.vvp, *simulator_lib, str(executable),
                             *simulator_args], capture_output=True, text=True)
    if result.returncode:
        print(result.stdout, end="")
        print(result.stderr, end="")
        result.check_returncode()
    return result.stdout
