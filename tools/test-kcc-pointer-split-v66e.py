#!/usr/bin/env python3
"""Execute the original pointer regressions through the production phases."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]
P10RUN=Path(os.environ["PDP10_PREFIX"])/"bin/p10run"
FIXTURES=("byteptr_struct_ptr_member_more.c",
          "kcc-gnu-align-void-pointer-v35e.c",
          "kcc-byteptr-negative-live-v66e.c",
          "kcc-byteptr-register-minus-v66v.c")

def check_negative_wire(work, phases):
    """Verify real KGEN register-decrement records and KOPT bounds checks."""
    data=(work/"probe.kp").read_bytes()
    assert data[:7]==b"KPCODED"
    version=int.from_bytes(data[7:12],"big")
    if version < 31:
        return  # Historical compiler can still run the semantic regression.
    pos=37
    records=[]
    while pos < len(data):
        kind=int.from_bytes(data[pos:pos+5],"big")
        count=int.from_bytes(data[pos+5:pos+10],"big")
        pos+=10
        end=pos+5*count
        assert end<=len(data)
        words=[int.from_bytes(data[i:i+5],"big") for i in range(pos,end,5)]
        if kind==22 and words and words[0]==37:
            assert count==4
            records.append((pos,words))
        pos=end
    for bpw in (2,4):
        # Two decrements of the same preserved ABI parameter (AC10..AC14).
        regs=[w[1] for _,w in records if 0o10<=w[1]<=0o14
              and w[2:]==[1,bpw]]
        assert len(regs)>=2 and len(set(regs))<len(regs), records
    pos=records[0][0]
    for field,value in ((1,0),(1,0o16),(2,0),(3,0),(3,37)):
        offset=pos+5*field
        bad=data[:offset]+value.to_bytes(5,"big")+data[offset+5:]
        (work/"bad.kp").write_bytes(bad)
        result=subprocess.run([str(phases/"kopt"),"bad.kp","-o","bad.s"],
                              cwd=work,capture_output=True,timeout=60)
        assert result.returncode!=0,(field,value,result.stderr)
    print("PASS v31 register-decrement records and five invalid operands",flush=True)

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
        text=(ROOT/"tests/semantic/regression"/fixture).read_text()
        (work/"probe.c").write_text(text)
        crt="crt0.s" if fixture==FIXTURES[0] else "crt0-upstream-v1.s"
        for cpu in ("pdp6","ka10","ki10","ks10"):
            for opt in ("-O","-n"):
                flags=["-Pgnu99",opt,"-x="+cpu,"-m=gas"]
                with (work/"probe.kpt").open("wb") as stream:
                    subprocess.run([str(phases/"kcpp"),*flags,"probe.c"],cwd=work,
                                   stdout=stream,check=True,timeout=60)
                for phase,src,dst in (("kparse","probe.kpt","probe.kir"),
                                      ("kgen","probe.kir","probe.kp")):
                    subprocess.run([str(phases/phase),*flags,"-S",src,"-o",dst],
                                   cwd=work,check=True,timeout=60)
                subprocess.run([str(phases/"kopt"),"probe.kp","-o","probe.s"],
                               cwd=work,check=True,timeout=60)
                if (fixture==FIXTURES[-1] and cpu in ("pdp6","ka10","ki10")
                        and opt=="-O"):
                    check_negative_wire(work,phases)
                cmd=[str(P10RUN),"--machine",cpu,"--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","100000000",
                     "--timeout","30","--workdir",str(work/("run"+str(total))),
                     "--name","probe","--expect","__test_exit=0",
                     str(ROOT/"support"/crt),str(work/"probe.s")]
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=45)
                assert r.returncode==0,(fixture,cpu,opt,r.stdout,r.stderr)
                total+=1
                print("PASS",fixture,cpu,opt,flush=True)
    print("%d actual split-pipeline executions PASS"%total)


def main():
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-pointer-split-v66e.",dir=tmp) as path:
        split_checks(Path(path))

if __name__=="__main__":
    main()
