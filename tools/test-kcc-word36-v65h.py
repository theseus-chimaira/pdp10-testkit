#!/usr/bin/env python3
"""Check GNU WORD36 initializer arithmetic, not just compiler acceptance."""
import os
from pathlib import Path
import subprocess
import tempfile
from compiler_negative_policy_v1 import check_kcc_rejection

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(os.environ["PDP10_PREFIX"]) / "bin"
FIX = ROOT / "misc/kcc-regression"
MASK = (1 << 36) - 1

BAD = (
    ("gnu99", "int f(void) { int x; static unsigned long y=(unsigned long)&x; return y; }"),
    ("gnu99", "extern int *p; unsigned long x=(unsigned long)p+1;"),
    ("gnu99", "extern int a,b; unsigned long x=(unsigned long)&a+(unsigned long)&b;"),
    ("gnu99", "extern int a; unsigned long x=(unsigned long)(unsigned char)(unsigned long)&a;"),
    ("gnu99", "extern int a; unsigned char x=(unsigned long)&a;"),
    ("c89", "extern int a; unsigned long x=(unsigned long)&a+1;"),
    ("c99", "extern int a; unsigned long x=(unsigned long)&a+1;"),
)

def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PATH=str(BIN)+os.pathsep+os.environ.get("PATH",""))
    passed = bad = 0
    with tempfile.TemporaryDirectory(prefix="kcc-word36-v65h.", dir=tmp) as d:
        work = Path(d)
        src = work/"probe.c"
        asm = work/"probe.s"
        for cpu in ("pdp6","ka10","ki10","ks10"):
            for opts in ([],["-n"]):
                common = [str(BIN/"kcc"),"-S","-v=nostats","-m=gas","-x="+cpu,*opts,
                          "-o",str(asm)]
                for mode in ("gnu89","gnu99"):
                    src.write_bytes((FIX/"kcc-word36-v65h.c").read_bytes())
                    r = subprocess.run(common+["-P"+mode,str(src)],cwd=work,
                                       capture_output=True,text=True,timeout=30)
                    assert r.returncode==0,(cpu,opts,mode,r.stdout,r.stderr)
                    assert asm.read_text().count("%WORD36(")==6
                    tag=cpu+"-"+mode+("-noopt" if opts else "-opt")
                    rd=work/tag
                    subprocess.run([str(BIN/"p10run"),"--machine",cpu,"--mode","deposit",
                        "--start","1000","--exec-mode","step","--step-limit","18000000",
                        "--timeout","30","--workdir",str(rd),"--name","probe",
                        "--expect","__test_exit=0",str(FIX/"semantic-crt0.s"),str(asm),
                        str(FIX/"kcc-word36-v65h-definition.s")],env=env,cwd=work,
                        check=True,timeout=45,stdout=subprocess.DEVNULL)
                    labels={a:int(b,8) for a,b in
                            (line.split() for line in (rd/"probe.map").read_text().splitlines())}
                    data=(rd/"probe.dxr").read_bytes()
                    words=[int.from_bytes(data[i:i+8],"little") for i in range(0,len(data),8)]
                    # The expected raw byte pointers are computed independently
                    # from architectural P/S fields, not KCC's emitted addend.
                    a=(0o331100<<18)+labels["anchor"]
                    w=labels["word"]
                    b=(0o001100<<18)+labels["byte"]
                    expected=[a-0x10000000-1,w+0o777777,b+1,None,
                              w-0o400000000000,a-1]
                    for i,value in enumerate(expected):
                        if value is not None:
                            assert words[3+labels["v%d"%i]-0o1000]==value&MASK,(tag,i)
                    passed+=1
                for mode,source in BAD:
                    src.write_text(source+"\n",encoding="ascii")
                    r=subprocess.run(common+["-P"+mode,str(src)],cwd=work,
                                     capture_output=True,text=True,timeout=30)
                    assert check_kcc_rejection(r.returncode,r.stdout+r.stderr) is None,(cpu,opts,source,r.stdout,r.stderr)
                    bad+=1
    print("PASS: %d linked WORD36 executions, %d independent linked-word checks, %d rejection checks" %
          (passed,passed*5,bad))

if __name__=="__main__":
    main()
