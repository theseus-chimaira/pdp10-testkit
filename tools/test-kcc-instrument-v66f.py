#!/usr/bin/env python3
"""Real split profiling, exact caller PC, destructive hooks and disabled mode."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]
P10RUN=Path(os.environ["PDP10_PREFIX"])/"bin/p10run"
FIXTURES=(ROOT/"tests/semantic/upstream/extensions/eeprof-1.c",
          ROOT/"tests/semantic/regression/kcc-instrument-abi-v66f.c",
          ROOT/"misc/kcc-regression/kcc-profile-callsite-v66f.c")

def split_checks(work):
    phase_dir=os.environ.get("KCC_PHASE_BIN")
    if phase_dir:
        phases=Path(phase_dir)
    else:
        phases=work
        source=Path(os.environ.get("KCC_SOURCE",Path.home()/"git/kcc")).resolve()
        fix=ROOT/"misc/kcc-regression"
        harness=(fix/"kcc-phase-byte-identity-20261006.sh").read_text()
        cc=os.environ.get("HOSTCC","cc")
        def build(pair):
            kind,phase=pair
            files=shlex.split(re.search("^"+kind+"_src='(.*)'$",harness,re.M)[1])
            target="kcpp" if kind=="cpp" else kind
            subprocess.run([cc,"-std=c99","-funsigned-char","-O2",
                            "-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                            "-DKCC_PHASE_"+phase+"=1",*files,
                            str(fix/"host-daimos-path-v1.c"),"-o",str(work/target)],
                           cwd=source,check=True,timeout=300)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(build,(("cpp","CPP"),("kparse","PARSE"),
                                 ("kgen","GEN"),("kopt","OPT"))))
    total=0
    for fixture in FIXTURES:
        (work/"probe.c").write_text(fixture.read_text())
        for cpu in ("pdp6","ka10","ki10","ks10"):
            for opt in ("-O","-n"):
                flags=["-Pgnu99",opt,"-x="+cpu,"-m=gas"]
                with (work/"probe.kpt").open("wb") as stream:
                    subprocess.run([str(phases/"kcpp"),*flags,"probe.c"],cwd=work,
                                   stdout=stream,check=True,timeout=60)
                # The parser owns the setting. The generator must obey KIR,
                # not require an additional command-line instrumentation flag.
                subprocess.run([str(phases/"kparse"),*flags,"-finstrument-functions",
                                "-S","probe.kpt","-o","probe.kir"],
                               cwd=work,check=True,timeout=60)
                subprocess.run([str(phases/"kgen"),*flags,"-S","probe.kir","-o","probe.kp"],
                               cwd=work,check=True,timeout=60)
                subprocess.run([str(phases/"kopt"),"probe.kp","-o","probe.s"],
                               cwd=work,check=True,timeout=60)
                asm=(work/"probe.s").read_text()
                assert re.search(r"(?im)^\s*pushj\s+17,__cpfn",asm),asm
                assert re.search(r"(?im)^\s*pushj\s+17,__cpfx",asm),asm
                cmd=[str(P10RUN),"--machine",cpu,"--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","100000000",
                     "--timeout","30","--workdir",str(work/("run"+str(total))),
                     "--name","probe","--expect","__test_exit=0",
                     str(ROOT/"support/crt0-upstream-v1.s"),
                     str(ROOT/"support/abort-v1.s"),str(work/"probe.s")]
                if fixture==FIXTURES[2]:
                    cmd.append(str(fixture.with_suffix(".s")))
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=45)
                assert r.returncode==0,(fixture,cpu,opt,r.stdout,r.stderr)
                total+=1
                print("PASS",fixture.name,cpu,opt,flush=True)
                if fixture==FIXTURES[0] and cpu=="pdp6":
                    # No hook call when explicitly disabled, including when
                    # the preceding option enabled it.
                    subprocess.run([str(phases/"kparse"),*flags,"-finstrument-functions",
                                    "-fno-instrument-functions","-S","probe.kpt","-o","off.kir"],
                                   cwd=work,check=True,timeout=60)
                    subprocess.run([str(phases/"kgen"),*flags,"-S","off.kir","-o","off.kp"],
                                   cwd=work,check=True,timeout=60)
                    subprocess.run([str(phases/"kopt"),"off.kp","-o","off.s"],
                                   cwd=work,check=True,timeout=60)
                    assert not re.search(r"(?im)^\s*pushj\s+17,__cpf[nx]",(work/"off.s").read_text())
    kir=(work/"probe.kir").read_bytes()
    version=int.from_bytes(kir[4:9],"big")
    assert version>=9
    old=b"KIR8"+(8).to_bytes(5,"big")+kir[9:]
    (work/"old.kir").write_bytes(old)
    assert subprocess.run([str(phases/"kgen"),"-Pgnu99","-n","-x=pdp6","-m=gas",
                           "-S","old.kir","-o","old.kp"],cwd=work,
                          capture_output=True,timeout=60).returncode!=0
    print("%d actual split-pipeline executions, disabled-mode and old-stream controls PASS"%total)


def main():
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-instrument-split-v66f.",dir=tmp) as path:
        split_checks(Path(path))

if __name__=="__main__":
    main()
