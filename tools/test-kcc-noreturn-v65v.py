#!/usr/bin/env python3
"""Check stable late library binding and actual noreturn reachability."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"
BIN = Path(os.environ["PDP10_PREFIX"]) / "bin"
CPUS = ("pdp6", "ka10", "ki10", "ks10")


def run(args, work, success=True):
    r = subprocess.run(list(map(str, args)), cwd=work, capture_output=True,
                       text=True, timeout=60)
    assert (r.returncode == 0) == success, (args, r.stdout, r.stderr)
    return r


def compile_controls(work):
    cases = (
        ("late", "void f(void){_exit(1);}\nstatic void _exit(int i){exit(i);}\n", True, "local"),
        ("external", "void f(void){_exit(1);}\n", True, "extern"),
        ("early", "static void _exit(int i){}\nvoid f(void){_exit(1);}\n", True, "prefix"),
        ("bad_result", "void f(void){_exit(1);}\nstatic int _exit(int i){return i;}\n", False, ""),
        ("bad_param", "void f(void){_exit(1);}\nstatic void _exit(double d){}\n", False, ""),
        ("ordinary", "void f(void){other(1);}\nstatic void other(int i){}\n", False, ""),
    )
    count = 0
    for cpu in CPUS:
        for mode in ("gnu89", "gnu99", "c99"):
            for opt in ("-O", "-n"):
                for tag, src, ok, shape in cases:
                    (work/"control.c").write_text("extern void exit(int);\n"+src)
                    accept = ok and not (mode == "c99" and tag == "late")
                    # Strict mode keeps the historical implicit-int
                    # declaration; an int definition therefore matches
                    # its type, with the existing external-linkage warning.
                    if mode == "c99" and tag == "bad_result":
                        accept = True
                    r = run([BIN/"kcc", "-P"+mode, opt, "-x="+cpu, "-m=gas",
                             "-S", "control.c", "-o", "control.s"], work, accept)
                    if accept:
                        asm = (work/"control.s").read_text()
                        if shape == "local":
                            assert re.search(r"(?m)^_exit:", asm), asm
                            assert not re.search(r"(?m)^\s*\.(globl|extern)\s+_exit\s*$", asm), asm
                        elif shape == "extern":
                            assert re.search(r"(?m)^\s*\.extern\s+_exit\s*$", asm), asm
                        elif shape == "prefix":
                            assert "$_exit:" in asm, asm
                    count += 1
    print("%d declaration/linkage controls PASS" % count, flush=True)


def split_checks(work):
    source = Path(os.environ.get("KCC_SOURCE", Path.home()/"git/kcc")).resolve()
    harness = (FIX/"kcc-phase-byte-identity-20261006.sh").read_text()
    cc = os.environ.get("HOSTCC", "cc")
    phases = (("cpp","CPP"),("kparse","PARSE"),("kgen","GEN"),("kopt","OPT"))
    def build(pair):
        kind, phase = pair
        files = shlex.split(re.search("^"+kind+"_src='(.*)'$", harness, re.M)[1])
        subprocess.run([cc,"-std=c99","-funsigned-char","-O2",
                        "-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                        "-DKCC_PHASE_"+phase+"=1",*files,
                        str(FIX/"host-daimos-path-v1.c"),"-o",str(work/kind)],
                       cwd=source,check=True,timeout=240)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(build, phases))
    # A distinct DOBJ provider deliberately fails if a local reference
    # incorrectly resolves to its exported _exit.
    (work/"provider.s").write_text(".text\n.globl _exit\n_exit:\n"
                                    "\tMOVEI 1,6\n\tJRST exit\n")
    for tag, fixture, dangling in (
        ("orig", ROOT/"tests/todo/generic/builtin-noret-1.c", "link_failure"),
        ("local", ROOT/"tests/semantic/regression/kcc-noreturn-linkage-v65v.c",
         "unreachable_v65v"),
    ):
        (work/"probe.c").write_bytes(fixture.read_bytes())
        for opt in ("-O", "-n"):
            common = ["-Pgnu99",opt,"-x=pdp6","-m=gas"]
            macros = []
            if opt == "-O":
                macros += ["-D__OPTIMIZE__=1"]
            with (work/"probe.kpt").open("wb") as stream:
                subprocess.run([str(work/"cpp"),*common,*macros,"probe.c"],cwd=work,
                               stdout=stream,check=True,timeout=30)
            run([work/"kparse",*common,"-S","probe.kpt","-o","probe.kir"],work)
            run([work/"kgen",*common,"-S","probe.kir","-o","probe.kp"],work)
            run([work/"kopt","probe.kp","-o","probe.s"],work)
            asm=(work/"probe.s").read_text()
            assert re.search(r"(?m)^_exit:",asm),asm
            assert not re.search(r"(?m)^\s*\.(globl|extern)\s+_exit\s*$",asm),asm
            # Native output can retain a parser-only .extern. That
            # declaration is not a relocation, and dlink ignores it.
            # Require no instruction reference and no fallback definition.
            body = "\n".join(line for line in asm.splitlines()
                             if not re.match(r"^\s*\.extern\s",line))
            assert (dangling in body) == (opt == "-n"),asm
            for cpu in CPUS:
                run([BIN/"p10run","--machine",cpu,"--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","18000000",
                     "--timeout","30","--workdir",work/(tag+"-"+opt[1:]+"-"+cpu),
                     "--name","probe","--expect","__test_exit=0",
                     ROOT/"support/crt0-upstream-v1.s",work/"probe.s",
                     ROOT/"support/exit-v1.s",ROOT/"support/abort-v1.s",
                     work/"provider.s"],work)
    print("16 full split-pipeline executions with independent external _exit PASS")
    # Old streams must fail closed instead of silently changing spelling.
    kir = (work/"probe.kir").read_bytes()
    assert kir[:3] == b"KIR" and int.from_bytes(kir[4:9],"big") >= 8
    (work/"old.kir").write_bytes(b"KIR7"+(7).to_bytes(5,"big")+kir[9:])
    run([work/"kgen","-Pgnu99","-n","-x=pdp6","-m=gas",
         "-S","old.kir","-o","old.kp"],work,False)
    kp = (work/"probe.kp").read_bytes()
    assert kp[:7] == b"KPCODED" and int.from_bytes(kp[7:12],"big") in (30,31,32,33)
    (work/"old.kp").write_bytes(kp[:7]+(26).to_bytes(5,"big")+kp[12:])
    run([work/"kopt","old.kp","-o","old.s"],work,False)
    print("2 older stream versions rejected")


def main():
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-noreturn-v65v.",dir=tmp) as name:
        work=Path(name)
        compile_controls(work)
        split_checks(work)


if __name__=="__main__":
    main()
