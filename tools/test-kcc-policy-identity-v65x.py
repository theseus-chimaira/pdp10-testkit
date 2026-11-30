#!/usr/bin/env python3
"""Check original ABI/relocation policies, with adversarial assembly mutations."""
import os
from pathlib import Path
import subprocess
import tempfile

from kcc_assembly_checks import failures

ROOT = Path(__file__).resolve().parents[1]
KCC = Path(os.environ["PDP10_PREFIX"]) / "bin/kcc"
FIX = ROOT / "tests/codegen/kcc-ported"


def verify(name, asm, edits):
    assert not failures(name, asm), (name, failures(name, asm))
    count = 0
    for old, new in edits:
        assert old in asm, (name, old)
        changed = asm.replace(old, new, 1)
        assert changed != asm and failures(name, changed), (name, old, new)
        count += 1
    return count


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="kcc-policy-v65x.",dir=tmp) as path:
        work = Path(path)
        for opt in ("-O","-n"):
            for name in ("shared-fixed-epilogue-codegen","preserved-blt",
                         "gnu-packed-bitptr-static-point-1",
                         "gnu-packed-bitptr-static-point-2"):
                source = FIX/(name+".c")
                asmfile = work/"out.s"
                p = subprocess.run([str(KCC),"-Pgnu99","-x=pdp6","-m=gas",opt,
                                    "-S",str(source),"-o",str(asmfile)],
                                   cwd=work,capture_output=True,text=True,timeout=30)
                assert p.returncode==0,(name,p.stdout,p.stderr)
                asm=asmfile.read_text()
                if name=="shared-fixed-epilogue-codegen":
                    total+=verify("shared-fixed-epilogue",asm,(
                        ("$multi_return:","$unrelated:"),
                        ("\tjrst\t%L1\n","\tjrst\t%L2\n"),
                        ("\tjrst\t0(6)","\tpopj\t17,\n\tjrst\t0(6)"),
                        ("$multi_return:","multi_return:\n$multi_return:"),
                    ))
                elif name=="preserved-blt":
                    total+=verify(name,asm,(
                        ("BLT\t0,013","BLT\t0,012"),
                        ("HRLI\t0,010","HRLI\t0,011"),
                        ("[5,,5]","[5,,4]"),
                        ("MOVEI\t0,-4(17)","MOVEI\t0,-3(17)"),
                        ("SUB\t17,[5,,5]","SUB\t17,[4,,4]"),
                        ("keep4_auto:","keep4_auto:\n\tpush\t17,010"),
                    ))
                else:
                    # For multiple initializers, corrupt all relevant
                    # instances before asking the existence oracle.
                    check="gnu-packed-static-point"
                    assert not failures(check,asm),failures(check,asm)
                    for bad in (asm.replace("POINT 1,$g,5","POINT 2,$g,5"),
                                asm.replace("POINT 1,$g,5","POINT 1,$g,6"),
                                asm.replace("POINT 1,$g,5","POINT 1,g,5"),
                                asm.replace("$g:","$other:"),
                                asm+"\n.globl q,$g\n"):
                        assert bad!=asm and failures(check,bad),(name,bad)
                        total+=1
    print("8 real assembly positives and %d negative mutations PASS"%total)

if __name__=="__main__":
    main()
